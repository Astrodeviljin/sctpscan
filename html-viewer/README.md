# Lecteur HTML local

Petit outil pour lire tes pages `.html` (avec leurs photos, CSS…) en local, dans ton navigateur.

## Utilisation

Il faut seulement Python 3 (rien à installer en plus).

```
python viewer.py "C:\chemin\vers\mon dossier"
```

- Sans dossier : il prend le dossier où tu te trouves.
- Tu peux aussi donner directement un fichier : `python viewer.py page.html`
- Sous Windows tu peux aussi glisser le dossier sur `viewer.py`.

Le navigateur s'ouvre tout seul avec :
- **Pages** : toutes les pages HTML du dossier et des sous-dossiers, avec une recherche.
- **Photos** : une galerie de toutes les images ; clic pour agrandir, flèches ← → pour défiler, Échap pour fermer.

`Ctrl+C` dans le terminal pour arrêter. Tout reste sur ton ordi (serveur sur 127.0.0.1 uniquement).
