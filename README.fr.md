# pixfeather

[English](README.md)

pixfeather convertit un dossier d'images JPEG, PNG et WebP en WebP ou AVIF, et montre le poids gagné.

![Terminal montrant le poids de quatre photos avant et après conversion](docs/report.png)

## Installation

Il faut Python 3.11 ou plus récent et [pipx](https://pipx.pypa.io).

```
pipx install git+https://github.com/0qjr/pixfeather
```

## Utilisation

### Convertir un dossier

```
$ pixfeather ./photos --format webp --max-width 1920 --quality 80
Fichier        Résultat          Avant     Après  Gain
aldrin.jpg     aldrin.webp      2,6 Mo  625,7 ko  76 %
curiosity.jpg  curiosity.webp   3,0 Mo  557,3 ko  81 %
earth.jpg      earth.webp       6,5 Mo  319,6 ko  95 %
wave.jpg       wave.webp        2,4 Mo  506,8 ko  78 %
Total          webp            14,4 Mo    2,0 Mo  86 %
```

Le gain comprend la réduction à 1920 pixels. Les résultats vont dans `photos-web`, à côté de `photos`, avec les mêmes sous-dossiers. Les originaux ne sont jamais modifiés.

Ces quatre images sont dans le domaine public et viennent de Wikimedia Commons :

* [aldrin.jpg](https://commons.wikimedia.org/wiki/File:Aldrin_Apollo_11.jpg), NASA
* [curiosity.jpg](https://commons.wikimedia.org/wiki/File:Curiosity_Self-Portrait_at_%27Big_Sky%27_Drilling_Site.jpg), NASA
* [earth.jpg](https://commons.wikimedia.org/wiki/File:The_Earth_seen_from_Apollo_17.jpg), NASA
* [wave.jpg](https://commons.wikimedia.org/wiki/File:Tsunami_by_hokusai_19th_century.jpg), Hokusai

### Plusieurs largeurs et balises picture

```
pixfeather ./photos --widths 480,960,1920 --format webp,avif --html
```

Chaque image donne un fichier par largeur et par format. `pictures.html` contient une balise par image :

```html
<picture>
  <source type="image/avif" srcset="aldrin-480.avif 480w, aldrin-960.avif 960w, aldrin-1920.avif 1920w" sizes="100vw">
  <source type="image/webp" srcset="aldrin-480.webp 480w, aldrin-960.webp 960w, aldrin-1920.webp 1920w" sizes="100vw">
  <img src="aldrin-1920.webp" alt="" width="1920" height="1920" loading="lazy">
</picture>
```

Remplissez `alt` avec une description de l'image, et réglez `sizes` sur la largeur qu'elle occupe dans votre page.

### Essayer sans écrire

```
pixfeather ./photos --dry-run
```

Les images sont converties en mémoire : les poids sont exacts, et cela prend autant de temps qu'une conversion.

## Ce que deviennent les images

* Une image n'est jamais agrandie. Si une largeur demandée dépasse celle de l'image, sa propre largeur est utilisée.
* La transparence est conservée.
* L'orientation EXIF est appliquée, puis toutes les métadonnées sont retirées, dont la position GPS.
* Les couleurs sont converties en sRGB avant le retrait du profil de couleurs.
* `photo.jpg` et `photo.png` dans le même dossier donnent `photo-jpg.webp` et `photo-png.webp`.
* Un résultat plus lourd que son original est gardé et signalé dans le tableau.
* Une image corrompue est signalée et les autres sont quand même converties.

## Configuration

Il n'y a pas de fichier de configuration. Les options sont :

| Option | Effet |
| --- | --- |
| `--output` | dossier de sortie, par défaut le nom du dossier suivi de `-web` |
| `--format` | `webp`, `avif` ou `webp,avif`, par défaut `webp` |
| `--quality` | de 1 à 100, par défaut 80 pour WebP et 60 pour AVIF |
| `--max-width` | réduit à cette largeur les images plus larges |
| `--widths` | crée plusieurs largeurs, incompatible avec `--max-width` |
| `--html` | écrit `pictures.html` dans le dossier de sortie |
| `--dry-run` | n'écrit rien |
| `--force` | remplace les fichiers déjà présents dans le dossier de sortie |
| `--lang` | `en` ou `fr`, par défaut la langue du système |

`--quality` s'applique à tous les formats choisis. Les deux échelles ne sont pas équivalentes : sur les photos ci-dessus, l'AVIF à 80 est plus lourd que le WebP à 80.

Codes de sortie : 0 si aucune conversion n'a échoué, 1 si au moins une image a échoué, 2 en cas d'erreur.

## Limites connues

* Les images PNG et WebP animées sont ignorées et signalées. Les fichiers GIF et HEIC sont ignorés.
* Les images de plus de 179 millions de pixels environ sont refusées. WebP accepte au plus 16 383 pixels par côté.
* Les images 16 bits sont réduites à 8 bits par couleur.
* Les fichiers et dossiers cachés sont ignorés.

## Licence

[MIT](LICENSE)
