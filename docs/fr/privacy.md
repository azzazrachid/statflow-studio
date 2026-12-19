# Confidentialité

- StatFlow Studio fonctionne **entièrement hors ligne**. Il ne demande aucun compte et n'envoie **aucune
  télémétrie**.
- Vos données restent sur votre ordinateur. Les fichiers ouverts depuis la version navigateur sont copiés
  dans `%LOCALAPPDATA%\org.statflow.studio\uploads` ; l'application de bureau lit les fichiers là où ils
  sont.
- Le moteur d'analyse n'accepte que les connexions venant de votre propre ordinateur (`127.0.0.1`), avec un
  jeton secret créé à chaque lancement.
- **L'IA du Flow Guide est désactivée par défaut.** Si vous choisissez un modèle local (Ollama), rien ne quitte
  votre ordinateur. Si vous choisissez Claude avec votre propre clé, le modèle reçoit les noms de colonnes,
  les étiquettes et des résumés — **jamais vos lignes**, sauf si vous activez vous-même *autoriser les
  lignes*. Votre clé est conservée dans le Gestionnaire d'identification de Windows, jamais dans un fichier
  de réglages. Les nombres écrits par le modèle sont vérifiés par rapport à vos résultats.
- Les rapports et le code exporté sont écrits uniquement là où vous les enregistrez. « Reprendre là où vous
  vous êtes arrêté » garde votre dernier flux de travail (pas vos données) dans le stockage local de l'application.
- StatFlow Academy enregistre vos progrès sur votre ordinateur uniquement.
- Les futures mesures d'usage (pour l'étude de recherche) seront **facultatives, stockées localement**, et
  exportées seulement par vous.
