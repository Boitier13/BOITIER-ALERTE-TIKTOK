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
