#!/usr/bin/env python3
"""Téléchargeur YouTube : PySide6 + yt-dlp + ffmpeg."""
import os
import shutil
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QProgressBar, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)
from yt_dlp import YoutubeDL

HOTES = {"youtube.com", "www.youtube.com", "m.youtube.com",
         "music.youtube.com", "youtu.be"}

# Dans le .exe, ffmpeg et Deno embarqués sont extraits dans _MEIPASS
if getattr(sys, "frozen", False):
    os.environ["PATH"] = sys._MEIPASS + os.pathsep + os.environ["PATH"]

# Options yt-dlp communes à l'analyse et au téléchargement
COMMUNES = {}

STYLE = """
QWidget { background: #ffffff; color: #17212b; font-size: 14px; }
QLabel#titre { font-size: 24px; font-weight: 700; }
QLineEdit { border: 2px solid #1464d2; border-radius: 6px; padding: 10px; }
QPushButton { background: #1464d2; color: white; border: 0;
              border-radius: 6px; padding: 9px 18px; }
QPushButton:hover, QPushButton:focus { background: #0d4c9f; }
QPushButton:disabled { background: #aab4c0; }
QHeaderView::section { background: #eef3fa; border: 0; padding: 8px; }
QProgressBar { border: 1px solid #c5ced9; border-radius: 6px; text-align: center; }
QProgressBar::chunk { background: #1d9a5b; }
"""


class Analyse(QThread):
    pret = Signal(dict, bytes)
    erreur = Signal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            with YoutubeDL({"noplaylist": True, "quiet": True, **COMMUNES}) as ydl:
                info = ydl.extract_info(self.url, download=False)
        except Exception as e:
            self.erreur.emit(str(e))
            return
        try:
            adresse = f"https://i.ytimg.com/vi/{info['id']}/mqdefault.jpg"
            image = urllib.request.urlopen(adresse, timeout=10).read()
        except Exception:
            image = b""  # la miniature est facultative
        self.pret.emit(info, image)


class Telechargement(QThread):
    progres = Signal(int, str)
    fini = Signal(str)
    erreur = Signal(str)

    def __init__(self, url, dossier, qualite, audio):
        super().__init__()
        self.url, self.dossier = url, dossier
        self.qualite, self.audio = qualite, audio

    def suivi(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            pct = int(d.get("downloaded_bytes", 0) * 100 / total) if total else 0
            piste = d.get("info_dict", {}).get("vcodec")
            nom = "audio" if piste == "none" else "vidéo"
            self.progres.emit(min(pct, 100), f"Téléchargement {nom}")
        elif d["status"] == "finished":
            self.progres.emit(100, "Traitement")

    def run(self):
        suffixe = f"{self.qualite}{'kbps' if self.audio else 'p'}"
        options = {
            **COMMUNES,
            "noplaylist": True,
            "quiet": True,
            "noprogress": True,
            "progress_hooks": [self.suivi],
            "outtmpl": str(Path(self.dossier) /
                           f"%(title).150B [%(id)s] {suffixe}.%(ext)s"),
        }
        if self.audio:
            options["format"] = "ba/b"
            options["postprocessors"] = [{
                "key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                "preferredquality": str(self.qualite)}]
        else:
            options["format"] = "bv*+ba/b"
            options["format_sort"] = [f"res:{self.qualite}",
                                      "vcodec:h264", "acodec:m4a"]
            options["merge_output_format"] = "mp4"
            options["postprocessors"] = [{
                "key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}]
        try:
            with YoutubeDL(options) as ydl:
                ydl.download([self.url])
            self.fini.emit(self.dossier)
        except Exception as e:
            self.erreur.emit(str(e))


def taille(octets):
    return f"≈ {octets / 1_048_576:.1f} Mo" if octets else "inconnue"


class Fenetre(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Téléchargeur YouTube")
        self.resize(700, 640)
        self.dossier = str(Path.home())
        self.url = ""
        self.tache = None

        page = QVBoxLayout(self)
        page.setContentsMargins(30, 25, 30, 25)
        page.setSpacing(12)

        titre = QLabel("Téléchargeur YouTube", objectName="titre")
        titre.setAlignment(Qt.AlignCenter)
        page.addWidget(titre)

        ligne = QHBoxLayout()
        self.champ = QLineEdit(placeholderText="Collez le lien YouTube ici")
        self.bouton = QPushButton("Démarrer")
        self.champ.returnPressed.connect(self.analyser)
        self.bouton.clicked.connect(self.analyser)
        ligne.addWidget(self.champ)
        ligne.addWidget(self.bouton)
        page.addLayout(ligne)

        self.session = QCheckBox("Utiliser ma session Firefox")
        self.session.toggled.connect(self.changer_session)
        self.session.setChecked(True)
        page.addWidget(self.session)

        self.miniature = QLabel(alignment=Qt.AlignCenter)
        self.infos = QLabel(alignment=Qt.AlignCenter, wordWrap=True)
        self.infos.setTextFormat(Qt.PlainText)
        page.addWidget(self.miniature)
        page.addWidget(self.infos)

        self.onglets = QTabWidget()
        self.videos, self.audios = self.tableau(), self.tableau()
        self.onglets.addTab(self.videos, "Vidéo MP4")
        self.onglets.addTab(self.audios, "Audio MP3")
        page.addWidget(self.onglets, 1)

        choix = QPushButton("Changer de dossier")
        choix.clicked.connect(self.choisir)
        self.lieu = QLabel(f"Dossier : {self.dossier}", wordWrap=True)
        bas = QHBoxLayout()
        bas.addWidget(self.lieu, 1)
        bas.addWidget(choix)
        page.addLayout(bas)

        self.barre = QProgressBar()
        self.etat = QLabel(wordWrap=True)
        self.etat.setTextFormat(Qt.PlainText)
        page.addWidget(self.barre)
        page.addWidget(self.etat)
        if not shutil.which("ffmpeg"):
            self.etat.setText("ffmpeg est introuvable : installez-le pour "
                              "fusionner la vidéo et créer les MP3.")

    def tableau(self):
        t = QTableWidget(0, 3)
        t.setHorizontalHeaderLabels(["Qualité", "Taille", ""])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(46)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        return t

    def ajouter(self, table, texte, octets, qualite, audio):
        n = table.rowCount()
        table.insertRow(n)
        table.setItem(n, 0, QTableWidgetItem(texte))
        table.setItem(n, 1, QTableWidgetItem(taille(octets)))
        b = QPushButton("Télécharger")
        b.clicked.connect(lambda: self.telecharger(qualite, audio))
        table.setCellWidget(n, 2, b)

    def occuper(self, oui):
        for w in (self.bouton, self.champ, self.onglets, self.session):
            w.setEnabled(not oui)

    def changer_session(self, oui):
        if oui:
            COMMUNES["cookiesfrombrowser"] = ("firefox",)
        else:
            COMMUNES.pop("cookiesfrombrowser", None)

    def lancer(self, tache):
        self.tache = tache
        self.occuper(True)
        tache.erreur.connect(self.echec)
        tache.finished.connect(lambda: self.occuper(False))
        tache.start()

    def analyser(self):
        if self.tache and self.tache.isRunning():
            return
        url = self.champ.text().strip()
        if "://" not in url:
            url = "https://" + url
        if urlparse(url).hostname not in HOTES:
            self.etat.setText("Ce n'est pas un lien YouTube valide.")
            return
        print("Session Firefox :", "oui" if COMMUNES else "non", flush=True)
        self.url = url
        self.videos.setRowCount(0)
        self.audios.setRowCount(0)
        self.miniature.clear()
        self.infos.clear()
        self.barre.setValue(0)
        self.etat.setText("Analyse du lien…")
        tache = Analyse(url)
        tache.pret.connect(self.afficher)
        self.lancer(tache)

    def afficher(self, info, image):
        if info.get("_type") == "playlist" or info.get("is_live"):
            self.etat.setText("Les playlists et les directs ne sont pas pris en charge.")
            return
        duree = int(info.get("duration") or 0)
        self.infos.setText(f"{info.get('title', '')}\n"
                           f"Durée : {duree // 60}:{duree % 60:02d}")
        photo = QPixmap()
        if photo.loadFromData(image):
            self.miniature.setPixmap(photo.scaledToWidth(
                260, Qt.SmoothTransformation))

        formats = info.get("formats", [])
        poids = lambda f: f.get("filesize") or f.get("filesize_approx") or 0
        son = max((poids(f) for f in formats if f.get("vcodec") == "none"),
                  default=0)
        qualites = {}
        for f in formats:
            if f.get("vcodec") in (None, "none") or not f.get("height"):
                continue
            res = min(f["height"], f.get("width") or f["height"])
            if res < 144:
                continue
            total = poids(f) + (son if f.get("acodec") == "none" else 0)
            qualites[res] = max(qualites.get(res, 0), total if poids(f) else 0)
        for res in sorted(qualites, reverse=True):
            self.ajouter(self.videos, f"{res}p", qualites[res], res, False)
        for debit in (320, 192, 128):
            self.ajouter(self.audios, f"{debit} kbps",
                         duree * debit * 125, debit, True)
        self.etat.setText("Choisissez une qualité.")

    def choisir(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier", self.dossier)
        if d:
            self.dossier = d
            self.lieu.setText(f"Dossier : {d}")

    def telecharger(self, qualite, audio):
        if not shutil.which("ffmpeg"):
            self.etat.setText("Installez ffmpeg puis relancez l'application.")
            return
        self.barre.setValue(0)
        tache = Telechargement(self.url, self.dossier, qualite, audio)
        tache.progres.connect(self.avancer)
        tache.fini.connect(
            lambda d: self.etat.setText(f"Téléchargé dans {d}"))
        self.lancer(tache)

    def avancer(self, pct, texte):
        self.barre.setValue(pct)
        self.etat.setText(texte)

    def echec(self, message):
        self.etat.setText(f"Échec : {message[:300]}")

    def closeEvent(self, event):
        if self.tache and self.tache.isRunning():
            self.etat.setText("Attendez la fin de l'opération avant de fermer.")
            event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    fenetre = Fenetre()
    fenetre.show()
    sys.exit(app.exec())
