# Prise en main en 5 minutes

**Ce que vous allez faire :** décrire un jeu de données et regarder une distribution, sans écrire de code.
**Durée :** 5 minutes.

1. **Lancez StatFlow Studio** et choisissez **Français** dans la liste des langues de la barre d'outils.
   L'écran d'accueil propose : *Ouvrir mes données*, *Essayer avec des données d'exemple* et *Partir d'un
   modèle*.
2. **Cliquez sur « Essayer avec des données d'exemple ».** Deux nœuds reliés apparaissent : **Lire un CSV**
   (le fichier `students.csv` : 300 étudiants fictifs, 12 variables) et **Décrire**. Ils s'exécutent
   automatiquement.
3. **Cliquez sur le nœud Décrire.** L'*Inspecteur* affiche :
    - *En mots* — une phrase par variable (moyenne, écart-type, médiane, n, valeurs manquantes), écrite
      uniquement à partir des nombres calculés ;
    - le tableau récapitulatif (n, manquantes, moyenne, écart-type, erreur type, min, quartiles, max,
      asymétrie, aplatissement).
4. **Ajoutez un histogramme.** Sous *Étapes suggérées*, cliquez sur **Histogramme**. Il est relié aux
   données et montre la première variable numérique. Choisissez **study_hours** dans *Variable* : trois
   barres très à droite révèlent des valeurs extrêmes (58, 61,5 et 70 heures par semaine) — à vérifier
   avant tout test.
5. **Enregistrez** avec **Enregistrer** (`Ctrl+S`). Le fichier `.sflow` garde le flux de travail et une
   empreinte de chaque résultat : le rouvrir plus tard donne des résultats identiques.

!!! tip "Vos propres données"
    Cliquez sur **Ouvrir des données** (ou déposez un fichier `.csv` sur la fenêtre). Les fichiers qui
    utilisent `;` comme séparateur et `,` comme marque décimale (Excel en français ou en arabe) sont pris
    en charge : ouvrez les *Réglages avancés* de Lire un CSV si besoin.

!!! note "Nombres"
    Les résultats gardent le point décimal (12.5), comme dans les normes APA et le code exporté. Les titres
    de rapports, les en-têtes de tableaux et les libellés des vérifications sont encore en anglais.

Suite : [visite de l'interface](../getting-started/interface.md) (en anglais).
