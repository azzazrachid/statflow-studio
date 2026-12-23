# Confidentialité

- StatFlow Studio fonctionne **entièrement hors ligne**. Il ne demande aucun compte et n'envoie **aucune
  télémétrie**.
- Vos données restent sur votre ordinateur. Les fichiers ouverts depuis la version navigateur sont copiés
  dans `%LOCALAPPDATA%\org.statflow.studio\uploads` ; l'application de bureau lit les fichiers là où ils
  sont.
- Le moteur d'analyse n'accepte que les connexions venant de votre propre ordinateur (`127.0.0.1`), avec un
  jeton secret créé à chaque lancement.
- **L'IA du Flow Guide est désactivée par défaut.** Si vous choisissez un modèle local (Ollama), rien ne quitte
  votre ordinateur. Avec **OpenCode**, les modèles passent par OpenCode sur cet ordinateur (vos modèles
  Ollama locaux, ou des modèles hébergés après connexion dans OpenCode) ; le modèle reçoit les noms de
  colonnes, les étiquettes et des résumés — **jamais vos lignes**, sauf si vous activez vous-même
  *autoriser les lignes*. Les clés restent dans OpenCode ou le Gestionnaire d'identification de Windows,
  jamais dans un fichier de réglages. Les nombres écrits par le modèle sont vérifiés par rapport à vos
  résultats.
- Les rapports et le code exporté sont écrits uniquement là où vous les enregistrez. « Reprendre là où vous
  vous êtes arrêté » garde votre dernier flux de travail (pas vos données) dans le stockage local de l'application.
- StatFlow Academy enregistre vos progrès sur votre ordinateur uniquement.
- **Les mises à jour ne sont recherchées que si vous le demandez** (*Rechercher des mises à jour* dans la
  palette de commandes) ou si vous activez *Vérifier au démarrage de StatFlow* (désactivé par défaut). Une
  vérification télécharge un petit fichier depuis GitHub (`latest.json`) ; rien sur vous ni sur vos données
  n'est envoyé. Une mise à jour n'est installée qu'avec votre accord, et seulement si sa signature
  correspond à la clé de StatFlow.
- **Journal d'utilisation (désactivé par défaut)** : si vous l'activez dans Réglages → Journal
  d'utilisation, StatFlow enregistre localement des comptages des fonctions utilisées, des exécutions, des
  erreurs et du temps jusqu'au premier résultat dans `%LOCALAPPDATA%\org.statflow.studio\telemetry`. Il ne
  contient aucune valeur de données, aucun nom de fichier ni texte de question, n'est jamais envoyé, et vous
  pouvez le lire, l'exporter ou l'effacer à tout moment.
