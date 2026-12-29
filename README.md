# Mon Y2mate en Python

Quand j’utilise Y2mate, il y a beaucoup de pubs et c’est chiant. J’ai donc créé ma propre application de bureau en Python : on colle un lien YouTube, on choisit la qualité et on télécharge, sans aucune pub.

## Lancer l’application

Il faut Python 3.10 ou plus récent et ffmpeg (`sudo apt install ffmpeg`).

La première fois :

```bash
python3 -m venv env
source env/bin/activate
pip install -U -r requirements.txt
```

Ensuite, à chaque utilisation :

```bash
source env/bin/activate
python3 telechargeur_youtube.py
```

## Utilisation

1. Collez le lien de la vidéo et cliquez sur **Démarrer**.
2. Choisissez l’onglet **Vidéo MP4** ou **Audio MP3**.
3. Si besoin, cliquez sur **Changer de dossier** (par défaut : votre dossier personnel).
4. Cliquez sur **Télécharger** à côté de la qualité voulue et attendez la fin.

## En cas de problème

- **« Sign in to confirm you’re not a bot »** : connectez-vous à YouTube dans Firefox et laissez la case **Utiliser ma session Firefox** cochée. Un compte secondaire est préférable.
- **Sans Firefox** : décochez la case.
- **Autre échec** : mettez à jour avec `pip install -U -r requirements.txt`.

Les playlists et les directs ne sont pas pris en charge. Téléchargez uniquement vos propres vidéos ou celles que vous avez le droit de copier. Ce projet n’est pas affilié à Y2mate.
# y2mate
