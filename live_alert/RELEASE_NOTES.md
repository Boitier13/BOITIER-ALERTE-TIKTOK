**LiveAlert TikTok 1.4.3 — Windows 64 bits**

**Correction de fond : TikTok refuse les requêtes d'une longue liste, et
LiveAlert le gérait mal.** Un seul refus arrêtait tout le tour : les pseudos
suivants n'étaient jamais contrôlés et restaient « en attente » indéfiniment.
C'est ce qui donnait l'impression que la fenêtre ne se renouvelait pas.

- **Un refus ne bloque plus la liste** : le pseudo passe en « pas de réponse »,
  LiveAlert souffle puis continue avec le suivant. Le tour s'arrête seulement
  après 4 refus d'affilée (et reprend tout seul, de plus en plus espacé).
- **Le tour suivant reprend où le précédent s'est arrêté** : les pseudos
  jamais contrôlés passent en premier. Avec 54 noms, tout le monde finit par
  être vu même si TikTok filtre.
- **LiveAlert n'invente plus « hors ligne »** : une page de contrôle
  (1 500 octets au lieu de 100 000) ou une réponse vide ne prouve rien, la
  ligne affiche « pas de réponse » — un doute, pas une conclusion.
- **L'API web sert de secours** quand la page est filtrée : un petit appel
  JSON suffit souvent à savoir si le créateur est en direct.
- **Pause entre deux pseudos adaptée à la taille de la liste** (≈ 1 s jusqu'à
  20 noms, ≈ 2,6 s à 54) : c'est ce qui évitera le blocage au départ.
- L'en-tête ajoute « N sans réponse » et « TikTok a refusé certains
  contrôles » quand c'est le cas, au lieu de laisser croire que tout va bien.
- Le **Diagnostic** termine maintenant par une ligne « Verdict » en français
  qui explique ce que LiveAlert conclut — ou refuse de conclure.

Conseil si presque tout est « pas de réponse » : ramène la liste à 20–30
créateurs. Avec 54 noms, TikTok finit toujours par filtrer l'adresse.

**LiveAlert TikTok 1.4.2 — Windows 64 bits**

**Correction importante : la fenêtre ne montre plus le passé comme s'il était
le présent.** Un direct terminé ne reste plus affiché « EN DIRECT » : chaque
ligne indique **quand** elle a été vérifiée pour la dernière fois
(« vérifié il y a 2 min »), et repasse en **« à re-vérifier »** quand
l'information a plus de 15 minutes — LiveAlert préfère avouer un doute plutôt
que d'afficher un état périmé.

- **Avancement visible** : en haut, « vérification en cours : 12 sur 54 »
  remplace le « prochain contrôle dans 0 min 00 s » qui semblait figé.
- **« en attente / pas encore vérifié »** au démarrage, le temps que le
  premier tour passe sur chaque pseudo.
- **« hors ligne »** affiche aussi son heure de contrôle (« vérifié il y a
  5 min »).
- Une ligne en **erreur** garde son ancien état mais l'annonce clairement, et
  la ligne d'état ajoute « dernier contrôle réussi il y a X » quand ça date.
- Rien d'autre ne change : mêmes réglages, mêmes pseudos, même `LiveAlert.exe`
  à double-cliquer (remplace simplement l'ancien).

**LiveAlert TikTok 1.4.1 — Windows 64 bits**

Télécharge `LiveAlert.exe` (ou `LiveAlert-Windows.zip` si tu préfères un
dossier), puis **double-clique** : la fenêtre s'ouvre. Rien à installer, pas
besoin de Python.

1. Ajoute tes créateurs dans la fenêtre : bouton **« Coller une liste… »** ou
   tape un pseudo dans le champ du bas puis `Entrée`.

   **Nouveau 1.2.2 — tu choisis, on ne t'impose rien :** après un collage ou
   un import de fichier, une fenêtre liste tous les créateurs trouvés
   (« déjà surveillé » pour ceux que tu as déjà). Tu sélectionnes ceux que tu
   veux (Ctrl+clic, Maj+clic, ou « Tout prendre ») puis « Ajouter la
   sélection ». Si tout tient dans les places libres, tout est pré-sélectionné.
2. Referme la fenêtre si tu veux : la surveillance continue dans l'icône près
   de l'horloge (clic droit → « Ouvrir la fenêtre »).
3. Bouton **« Tester la notification »** : un toast doit apparaître en bas à
   droite. Sinon : Paramètres Windows → Système → « Assistance à la
   concentration » → Désactivée, et notifications activées.
4. Coche **« Démarrer avec Windows »** pour un lancement automatique.

**Nouveau — deux cases en bas de la fenêtre :**

- « Démarrer avec Windows » : lancement automatique.
- « Me prévenir aussi des LIVE déjà en cours quand je lance LiveAlert » :
  décochée, tu n'es prévenu **que** quand un créateur *commence* un direct.
  Cochée (par défaut), un direct déjà en cours au lancement est signalé une
  fois, pour que tu saches que ça fonctionne.

Windows peut afficher « Windows a protégé votre PC » (programme non signé) :
clique sur **« Informations complémentaires »** puis **« Exécuter quand
même »**.

Place `LiveAlert.exe` dans un dossier à toi (par exemple `C:\LiveAlert`) :
`channels.txt` (ta liste), `config.json` et `livealert.log` sont créés à côté.

**Nouveau 1.4.1**

- `Ctrl+A` sélectionne toute la liste, `Suppr` supprime (confirmation
  adaptée, même avec 80 noms).
- **Clic droit** dans la liste : tout sélectionner, supprimer, ouvrir le
  LIVE, diagnostic, copier les pseudos.
- **Clic droit** dans un champ pour **coller** (et copier / couper / tout
  sélectionner). `Ctrl+V` complète.

**Nouveau 1.4.0**

- **Correction importante : un LIVE pouvait être annoncé « hors ligne ».**
  Deux causes trouvées : le programme cherchait la phrase « live est
  terminé » dans toute la page (elle y figure même quand ça tourne), et il
  concluait « hors ligne » sur un seul avis. Il demande maintenant un second
  avis à l'API du site, et ignore les LIVE recommandés d'autres créateurs
  qui apparaissent dans la page.
- **Bouton « Diagnostic »** : sélectionne un créateur, clique, et LiveAlert
  affiche tout ce que TikTok répond. Un bouton « Copier » pour me l'envoyer
  si quelque chose cloche.

**Nouveau 1.3.1**

- **Plafond à 80 créateurs** (au lieu de 50). Ta liste actuelle est conservée.
- **Bouton « Réglages… »** : les réglages se font maintenant dans une fenêtre
  (rythme des vérifications, nombre maximum de créateurs, son, ouverture au
  clic). Plus de fichier `.json` qui s'ouvre dans un éditeur de code.
- Le journal s'ouvre dans le Bloc-notes, jamais dans un IDE.

Aucun enregistrement, aucune clé, aucun service payant.
