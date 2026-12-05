# LiveAlert TikTok — mode d'emploi

Une **fenêtre** où tu gères ta liste (ajouter, coller, supprimer, voir qui
est en direct) et une **petite icône** près de l'horloge. Quand un créateur
que tu surveilles passe en LIVE sur TikTok, une **notification Windows**
apparaît. Rien d'autre : **aucun enregistrement**, aucune vidéo téléchargée.

> Ce programme est indépendant du reste du dépôt. Tu peux ignorer
> complètement l'outil d'enregistrement fourni à la racine.

---

## ⚡ Le plus simple : `LiveAlert.exe` (rien à installer)

**Télécharge, double-clique, c'est ouvert.** Pas de Python, pas de `.bat`,
pas de fichier à copier.

1. Télécharge l'exécutable (25 Mo, lien direct, pas de compte) :
   **https://github.com/Boitier13/BOITIER-ALERTE-TIKTOK/releases/latest/download/LiveAlert.exe**

   *Variante :* `LiveAlert-Windows.zip` (même chose dans un dossier, avec
   `LISEZ-MOI.txt`).
2. Mets-le dans un dossier à toi, par exemple `C:\LiveAlert` (crée le dossier,
   glisse le fichier dedans). Évite de le laisser dans « Téléchargements » :
   Windows peut le nettoyer.
3. **Double-clique dessus.** Windows affiche souvent « Windows a protégé
   votre PC » (le programme n'est pas signé, c'est normal et gratuit) :
   clique sur **« Informations complémentaires »** puis **« Exécuter quand
   même »**.
4. La fenêtre s'ouvre :
   - **« Coller une liste… »** : copie d'abord ta page « Abonnements » de
     TikTok (`Ctrl+A`, `Ctrl+C`), clique, puis « Ajouter ces pseudos » ;
   - ou tape un pseudo dans le champ du bas, puis `Entrée`.
5. Clique sur **« Tester la notification »** : un toast doit apparaître en
   bas à droite. S'il n'apparaît pas, lis le message affiché (il dit
   pourquoi) et va au § 10.
6. En bas de la fenêtre, deux cases à cocher :
   - **« Démarrer avec Windows »** : LiveAlert se lance tout seul à chaque
     démarrage ;
   - **« Me prévenir aussi des LIVE déjà en cours quand je lance LiveAlert »** :
     laisse cochée si tu veux savoir tout de suite qui est en direct ;
     décoche-la si tu ne veux être prévenu **que** du *début* des directs.

Les fichiers `channels.txt` (ta liste), `config.json` (réglages) et
`livealert.log` (journal) sont créés **à côté du `.exe`**. Ne les supprime
pas : c'est ta liste.

> L'icône reste près de l'horloge quand tu fermes la fenêtre : la
> surveillance continue. Clic droit dessus → « Ouvrir la fenêtre ».

*La suite de ce guide décrit la version Python (plus longue à installer,
utile seulement si tu veux modifier le programme ou si l'antivirus bloque
l'exécutable).*

---

## 1. Ce que ça fait (et ce que ça ne fait pas)

| ✅ Fait | ❌ Ne fait pas |
|---|---|
| Surveille en continu jusqu'à **80 pseudos** choisis par toi | N'enregistre pas les LIVE |
| Notification Windows + son quand un créateur passe en direct | Ne demande aucune clé, aucun abonnement |
| Clic sur la notification = le LIVE s'ouvre dans le navigateur | Ne se connecte pas à ton compte (sauf si tu ajoutes tes cookies) |
| **Fenêtre de gestion** : ajouter, coller, supprimer, voir qui est en direct | Ne t'oblige plus à taper dans un fichier `.txt` |
| Tourne en arrière-plan, icône dans les icônes cachées | Ne consomme quasiment rien (voir § 11) |
| Relit `channels.txt` tout seul : pas besoin de redémarrer | Ne marche pas si l'ordinateur est éteint (évidemment) |

**Délai normal de détection : moins de 3 minutes.** Un LIVE qui commence et
finit en moins de 3 minutes peut passer inaperçu : c'est le compromis pour
ne pas faire griller ton adresse IP par TikTok.

---

## 2. Ce qu'il te faut

- **Avec `LiveAlert.exe` : rien.** Windows 10 (ou 11), 64 bits.
- **Version Python (plus bas)** : Python 3.11 à 3.13, gratuit, installé une
  seule fois.
- Une connexion Internet.
- Environ 60 à 90 Mo de mémoire utilisée quand le programme tourne.

Aucune carte bancaire, aucune clé, aucun compte à créer.

---

## 3. Installation — 5 étapes

### Étape 1 — Installer Python (une seule fois)

1. Va sur **https://www.python.org/downloads/windows/**
2. Clique sur **« Python 3.12 … Windows installer (64-bit) »**.
3. Lance le fichier téléchargé.
4. **TRÈS IMPORTANT** : sur le premier écran, coche la case
   **« Add python.exe to PATH »** en bas, puis clique **« Install Now »**.
5. À la fin, clique **Close**.

*(Si tu as déjà Python installé, passe à l'étape 2. Peu importe la version
tant qu'elle est 3.11 ou plus récente.)*

### Étape 2 — Copier le dossier du programme

1. Récupère le dossier **`live_alert`** (il se trouve dans ce dépôt :
   `live_alert/`, à la racine, à côté de `src/` et `docs/`).
2. Copie-le dans un endroit fixe et simple, par exemple :
   **`C:\LiveAlert`**

   > Évite le Bureau ou « Téléchargements » : ces dossiers bougent et le
   > démarrage automatique casserait.

Le dossier doit contenir, entre autres : `LiveAlert.pyw`, `1-Installer.bat`,
`channels.txt`, `requirements.txt` et le sous-dossier `livealert`.

### Étape 3 — Double-cliquer sur `1-Installer.bat`

Une fenêtre noire s'ouvre et travaille 2 à 5 minutes :

```
[1/4] Python trouve : Python 3.12.x
[2/4] Creation de l'environnement isole .venv ...
[3/4] Installation des bibliotheques (2 a 5 minutes, sois patient) ...
[4/4] Preparation de l'icone et du raccourci sur le Bureau ...
```

À la fin, une question :

```
Demarrer automatiquement avec Windows ? [O/N]
```

→ Tape **O** puis Entrée si tu veux que LiveAlert se lance tout seul à
chaque démarrage de l'ordinateur (**recommandé**). Sinon tape **N**.

> Si Windows affiche un avertissement bleu (SmartScreen) : clique sur
> « Informations complémentaires » puis « Exécuter quand même ». Le fichier
> vient de ton dépôt, il ne fait rien d'autre que ce qui est décrit ici.

### Étape 4 — Démarrer LiveAlert

Double-clique sur le raccourci **« LiveAlert TikTok »** créé sur le Bureau.

Une **fenêtre de gestion** s'ouvre, avec la liste de tes créateurs :

```
┌──────────────────────────────────────────────────────────────────┐
│ 3/80 pseudos · 1 en direct     [Tester] [Vérifier] [Pause]       │
├──────────────────────────────────────────────────────────────────┤
│ Créateur              État          Détail                        │
│ @gros_createur_live   EN DIRECT     gros match ce soir            │
│ @cuisine_et_delices   hors ligne                                  │
│ @football_live_ci     en attente    pas encore vérifié            │
├──────────────────────────────────────────────────────────────────┤
│ Ajouter un pseudo : [____________________] [Ajouter]              │
│ [Coller une liste…] [Importer…] [Supprimer] [Réglages…] [Quitter] │
│ ☑ Me prévenir des LIVE déjà en cours   ☑ Démarrer avec Windows    │
└──────────────────────────────────────────────────────────────────┘
```

Une **petite icône verte** apparaît aussi près de l'horloge, dans la zone des
**icônes cachées** (flèche `^`). Si tu fermes la fenêtre, **la surveillance
continue** : pour la rouvrir, clic droit sur l'icône → « Ouvrir la fenêtre ».

Pour garder l'icône toujours visible : clic sur `^`, puis **glisse l'icône
vers la barre des tâches** ; ou clic droit sur la barre des tâches →
« Paramètres de la barre des tâches » → « Autres icônes de la zone de
notification » → active **LiveAlert TikTok**.

### Étape 5 — Ajouter tes pseudos (dans la fenêtre)

Trois boutons suffisent, plus besoin d'ouvrir un fichier :

- **Coller une liste…** : copie la page « Abonnements » de TikTok
  (`Ctrl+A`, `Ctrl+C`), clique, et **colle** (`Ctrl+V`). Le presse-papiers est
  déjà pré-rempli : il ne reste qu'à valider. Tout ce qui n'est pas un pseudo
  est ignoré.
- **Importer un fichier…** : choisis l'export TikTok `.json` ou un fichier
  texte ; même résultat.
- Dans les deux cas, une fenêtre **« Qui veux-tu surveiller ? »** s'ouvre :
  elle liste tout ce qui a été trouvé, marque ce que tu suis déjà, et tu
  choisis avec `Ctrl+clic` (ou **« Tout prendre »**, qui s'arrête aux places
  libres). Un seul nom tapé à la main s'ajoute directement, sans cette
  fenêtre.
- **Champ « Ajouter un pseudo »** : pour un seul nom, valide avec `Entrée`.

Les trois écritures sont acceptées : `nom`, `@nom`, ou l'adresse complète du
profil. La liste est enregistrée automatiquement, sans redémarrage.

> **Maximum 80 pseudos** (la fenêtre indique « 12/80 »). Au-delà, un message
> te prévient : supprime des lignes (sélection puis « Supprimer », ou touche
> `Suppr`) avant d'en ajouter d'autres.

> **Raccourcis pratiques** (ajoutés en 1.4.1) :
> `Ctrl+A` sélectionne **tous** les créateurs de la liste, `Suppr` les retire
> (avec confirmation) ; **clic droit** dans la liste ouvre un menu
> (tout sélectionner, supprimer, ouvrir le LIVE, diagnostic, copier les
> pseudos) ; **clic droit** dans un champ de saisie permet de **coller**,
> copier ou couper.

*Pour les cas particuliers (copier une liste ailleurs, script), le fichier
`channels.txt` reste utilisable : menu de l'icône → « Ouvrir la liste des
pseudos ». Il est relu tout seul.*

> **Maximum 80 pseudos.** Au-delà, les suivants sont ignorés (le journal
> l'indique). **Où trouver la liste de tes créateurs : voir § 4.**

---

## 4. Comment retrouver tes pseudos (la liste des créateurs)

**À savoir d'abord** : LiveAlert ne devine pas qui tu suis et ne « découvre »
pas de nouveaux créateurs. Il surveille **les noms que tu lui donnes**. Voici
comment récupérer ces noms, **les voir**, puis choisir ceux à garder.

### Étape 0 — voir la liste avant de choisir *(aucune modification)*

Glisse ton fichier (page copiée ou export TikTok) sur
**`4-Voir-ma-liste.bat`** : il affiche simplement tes pseudos, numérotés,
sans jamais toucher à ta liste de surveillance.

```
mes-abonnements.txt (54 Ko) : 128 pseudos trouvés

   1. @createur_a              (déjà surveillé)
   2. @createur_b
   3. @createur_c              <<< EN DIRECT
 128. @dernier
```

Tu réponds **O** à la question posée pour savoir **en plus qui est en direct
en ce moment** : c'est le meilleur indice pour repérer les créateurs qui font
des LIVE (compter environ 2 secondes par pseudo).

Ensuite, tu choisis :
- **tout garder** → glisse le fichier sur `5-Ajouter-depuis-un-fichier.bat` ;
- **garder une sélection** → ouvre `channels.txt` (menu de l'icône) et copie
  seulement les lignes qui t'intéressent.


### Méthode A — depuis ton profil TikTok sur le PC *(la plus directe)*

1. Va sur **https://www.tiktok.com** et connecte-toi (bouton « Se connecter »).
2. Ouvre ton profil : `https://www.tiktok.com/@ton_pseudo`
3. Clique sur **« Abonnements »** (ou « Following »).
4. **Fais défiler jusqu'en bas** : la liste se charge au fur et à mesure.
   Si elle est longue, descends par étapes et fais plusieurs copies.
5. Sur la page, `Ctrl+A` puis `Ctrl+C`.
6. Dans la fenêtre de LiveAlert, clique sur **« Coller une liste… »** : le
   texte est déjà là (`Ctrl+V` si besoin), clique sur « Ajouter ces pseudos ».
7. Une fenêtre **« Qui veux-tu surveiller ? »** liste tous les créateurs
   trouvés : sélectionne celles qui t'intéressent (`Ctrl+clic`), puis
   « Ajouter la sélection ». Rien n'est ajouté sans ton accord.

*Variante sans la fenêtre :* enregistre la copie dans un fichier texte et
glisse-le sur `4-Voir-ma-liste.bat` (affichage seul) ou
`5-Ajouter-depuis-un-fichier.bat` (ajout).

### Méthode B — l'export de données TikTok *(le plus complet, une seule fois)*

1. Sur tiktok.com : **Profil → Paramètres → Confidentialité → « Télécharger
   tes données »** (libellé variable : « Vos données » → « Télécharger »).
2. Choisis le format **JSON**, coche « tout l'historique » si proposé, valide.
3. TikTok prépare l'archive : de quelques minutes à 48 h. Tu reçois un lien
   (aussi dans tes notifications TikTok).
4. Télécharge le ZIP, **décompresse-le**, repère le fichier `.json` qui
   contient tes abonnements (souvent `user_data.json`).
5. **Glisse ce fichier sur `4-Voir-ma-liste.bat`** pour voir les noms, puis
   sur `5-Ajouter-depuis-un-fichier.bat` pour les ajouter.

C'est la seule méthode qui donne *toute* la liste d'un coup, sans dépendre du
défilement de la page web.

> **À cocher dans la page « Télécharger tes données » : « Profil et
> paramètres »** — c'est la catégorie qui contient tes abonnements. Inutile de
> cocher « Tout sélectionner » (archive plus grosse, préparation plus longue).
> L'import ne retient que **les créateurs que tu suis** : tes abonnés et ton
> propre compte sont ignorés, pour ne pas gaspiller les places.

### Méthode C — à la main

- Menu de l'icône → **« Ouvrir la liste des pseudos »** → un pseudo par ligne
  (`@nom`, `nom` ou l'adresse complète) → enregistrer.
- Ou en une commande :
  `".venv\Scripts\python.exe" LiveAlert.pyw --add @pseudo1 @pseudo2`

### Méthode D — en vrac dans le fichier

Colle n'importe quoi (page entière, liste d'adresses, morceau de JSON) dans
`channels.txt` : seuls les pseudos sont conservés. La commande
`--list` montre ce qui a été compris et ce qui a été ignoré.

### « Qui est en live maintenant ? »

- **Pendant la surveillance** : menu de l'icône → **« En direct »** liste les
  créateurs actuellement en LIVE parmi tes pseudos.
- **Tout de suite, une fois** : `2-Diagnostic.bat` affiche la liste complète
  avec `EN DIRECT` / `hors ligne`.
- **Pour découvrir de nouveaux créateurs** (hors de ta liste) : c'est
  l'onglet **https://www.tiktok.com/live** de TikTok. LiveAlert n'a pas
  vocation à les chercher : ajoute leurs pseudos à `channels.txt` et il les
  surveillera.

### Si l'ajout ne donne rien

| Message | Cause | Solution |
|---|---|---|
| `Aucun nouveau pseudo à ajouter` | Le fichier ne contient pas de pseudos reconnaissables | Vérifie qu'il s'agit bien de la liste (les noms affichés seuls ne suffisent pas), ou du bon `.json` |
| `La liste est déjà pleine` | 80 pseudos maximum | Supprime des lignes, ou augmente le plafond dans « Réglages… » |
| Le glisser-déposer ne fait rien | Windows bloque parfois le dépôt sur un `.bat` | Colle directement dans `channels.txt` (méthode C) |
| Uniquement des abonnés trouvés | Mauvais fichier / export sans la liste d'abonnements | Recoche « Profil et paramètres » et redemande l'export, ou utilise la méthode A |

> **Conseil de sélection** : garde en priorité les créateurs qui font des
> LIVE souvent. Tu disposes de 80 places (jusqu'à 200 dans « Réglages… »),
> mais plus la liste est longue, plus un tour complet est lent et plus
> TikTok risque de limiter ta connexion. Jusqu'à ~75 créateurs, tu restes
> prévenu en moins de 3 minutes.

## 5. Vérifier que tout marche vraiment

Double-clique sur **`2-Diagnostic.bat`**. Il fait trois choses :

1. **Envoie une notification de test** → tu dois voir apparaître un toast
   « LiveAlert : test réussi » en bas à droite.
2. **Vérifie tous tes pseudos une seule fois** et affiche un tableau :

```
  1/3  @fan_uno            hors ligne
  2/3  @fan_dos            EN DIRECT  salle 7461234567890123456  « Gros match »
  3/3  @fan_trois          hors ligne
------------------------------------------------------------
Résultat : 1 en direct, 2 hors ligne, 0 erreur(s)
```

3. **Affiche la liste réellement lue** dans `channels.txt`.

Si un pseudo est en direct pendant ce test, tu recevras aussi la vraie
notification.

---

## 6. Utiliser l'icône au quotidien

Clic droit sur l'icône (ou clic gauche : « Vérifier maintenant ») :

| Menu | Effet |
|---|---|
| **Ouvrir la fenêtre** | Ramène la fenêtre de gestion |
| *(ligne du haut)* | État : nombre de pseudos et qui est en direct |
| **En direct** → *Ouvrir @pseudo* | Ouvre le LIVE dans ton navigateur |
| **Vérifier maintenant** | Force un contrôle immédiat |
| **Ouvrir la liste des pseudos** | Ouvre `channels.txt` (utile pour copier la liste ailleurs) |
| **Ouvrir le journal** | Ouvre `livealert.log` (historique technique) |
| **Réglages…** | Ouvre la fenêtre de réglages (voir § 8) |
| **Tester une notification** | Envoie un toast de démonstration |
| **Mettre en pause** | Suspend la surveillance (icône grise) |
| **Quitter** | Ferme LiveAlert |

Couleurs de l'icône :

- 🟢 **verte** : la surveillance tourne, personne en direct ;
- 🔴 **rouge** : au moins un créateur est en direct ;
- ⚪ **grise** : en pause ;
- 🟠 **orange** : TikTok bloque temporairement les requêtes (le programme
  attend et réessaie tout seul).

---

## 7. Les fichiers du dossier

| Fichier | Rôle | À modifier ? |
|---|---|---|
| `channels.txt` | Ta liste (écrite par la fenêtre) | plus la peine d'y toucher |
| `config.json` | Réglages (rythme, son, etc.) | si besoin |
| `livealert.log` | Journal : ce qui a été vérifié, alertes, erreurs | non (lecture) |
| `state.json` | Mémoire des LIVE déjà signalés (évite les doublons) | non |
| `cookies.json` | Facultatif : aide si TikTok demande une connexion | voir § 10 |
| `.venv\` | Les bibliothèques Python installées | ne pas toucher |
| `2-Diagnostic.bat` | Test des notifications + vérification unique | à lancer |
| `1-Installer.bat` | Installe les bibliothèques (version Python seulement) | une fois |
| `LiveAlert.exe` | **La version simple** : double-clic, la fenêtre s'ouvre | rien à faire |
| `4-Voir-ma-liste.bat` | Affiche les pseudos d'un fichier, **sans rien modifier** | § 4 |
| `5-Ajouter-depuis-un-fichier.bat` | Ajoute les pseudos d'un fichier (glisser-déposer) | § 4 |
| *(avancé)* `--probe @pseudo` | Diagnostic détaillé de la réponse TikTok | si problème |
| `3-Creer-les-raccourcis.vbs` | (Re)crée les raccourcis Bureau / démarrage | au besoin |

---

## 8. Réglages

### Par la fenêtre (recommandé)

Bouton **« Réglages… »** dans la fenêtre (ou clic droit sur l'icône →
« Réglages… »). Tout se fait à la souris, sans fichier :

| Réglage | Ce que ça change |
|---|---|
| **Rythme des vérifications** | 2 / 3 / 5 / 10 minutes. Plus c'est lent, moins TikTok risque de bloquer |
| **Nombre maximum de créateurs** | 80 par défaut, jusqu'à 200 (voir la note ci-dessous) |
| **Son avec la notification** | le « ding » de Windows |
| **Ouvrir le LIVE au clic** | cliquer sur le toast ouvre le direct dans le navigateur |

### Le fichier `config.json` (avancé)

Les réglages sont enregistrés dans `config.json`, à côté du programme. Tu n'as
**pas** besoin de l'ouvrir : c'est la fenêtre qui l'écrit. Il ne sert qu'à
voir ou modifier les options qui n'ont pas de case (blocage TikTok, cookies,
etc.).

Ouvre-le avec le menu « Ouvrir les réglages », modifie, enregistre, puis
**quitte et relance** LiveAlert (icône → Quitter, puis raccourci du Bureau).

```json
{
  "check_interval_seconds": 180,
  "max_channels": 80,
  "region": "CH",
  "confirm_with_webcast": true,
  "use_tikrec_fallback": true,
  "open_live_on_click": true,
  "notification_sound": true,
  "notify_on_start_if_live": true,
  "alert_cooldown_hours": 6,
  "request_delay_seconds": 0.9,
  "request_delay_jitter_seconds": 0.8,
  "waf_max_backoff_seconds": 1800
}
```

| Réglage | Signification | Conseil |
|---|---|---|
| `check_interval_seconds` | Secondes entre deux tours complets | 180 (3 min) = bon équilibre. Ne descends pas sous 120. |
| `max_channels` | Nombre max de pseudos | 80 (réglable dans la fenêtre) |
| `region` | Région envoyée à TikTok pour une vérification de secours | laisse `CH` |
| `confirm_with_webcast` | Double-vérifie quand la page est ambiguë | `true` (évite les fausses alertes) |
| `use_tikrec_fallback` | Utilise le service gratuit tikrec.com **seulement** si la lecture directe échoue | `true` ; `false` = 100 % sans tiers |
| `open_live_on_click` | Clic sur la notification = ouvre le LIVE | `true` |
| `notification_sound` | Son Windows avec la notification | `true` |
| `notify_on_start_if_live` | Prévient au démarrage si quelqu'un est **déjà** en direct | `true` — case à cocher dans la fenêtre |
| `alert_cooldown_hours` | Délai avant de re-signaler le même LIVE après un redémarrage | 6 |
| `request_delay_seconds` / `..._jitter_seconds` | Pause (aléatoire) entre deux pseudos | laisse tel quel : c'est ce qui évite le blocage |
| `waf_max_backoff_seconds` | Attente maximum si TikTok bloque | 1800 (30 min) |

> Le programme impose lui-même un rythme minimum : avec 80 pseudos, un tour
> prend environ 1 minute, donc il ne descendra jamais sous ~2 minutes même
> si tu mets `60`.

---

## 9. Démarrage automatique, pause, arrêt

- **Démarrage avec Windows** : déjà fait si tu as répondu **O** à
  l'installateur. Sinon double-clique sur `3-Creer-les-raccourcis.vbs`
  (il crée le raccourci Bureau **et** celui du démarrage automatique).
  Pour annuler : supprime « LiveAlert TikTok » du dossier
  `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`
  (tape `shell:startup` dans la barre d'adresse de l'Explorateur).
- **Pause** : menu → « Mettre en pause ». L'icône devient grise.
- **Quitter** : menu → « Quitter ». (Fermer l'ordinateur suffit aussi.)
- **Ne pas lancer deux copies** : LiveAlert le détecte et prévient.

---

## 10. Dépannage

### La notification ne s'affiche pas

**D'abord : teste-la.**

- Dans la fenêtre : bouton **« Tester la notification »**.
- Ou `2-Diagnostic.bat` (en bas du rapport), ou :

```
"C:\LiveAlert\.venv\Scripts\python.exe" LiveAlert.pyw --test-notify
```

La fenêtre affiche la méthode utilisée et le message d'erreur exact.

**Les trois causes possibles, dans l'ordre :**

1. **Windows est en mode silencieux** — le test ne s'affiche pas non plus :
   - Paramètres → Système → **Assistance à la concentration** →
     « **Désactivée** » (Windows 10) ;
   - Paramètres → Système → **Notifications et actions** : notifications
     **activées** ; cherche « LiveAlert TikTok » et autorise-le ;
   - icône **lune** dans le centre de notifications (Ne pas déranger) : clic
     pour désactiver.
2. **Le créateur était déjà en direct quand LiveAlert a démarré** — c'est le
   cas le plus fréquent. Avant la version 1.1, seul un *changement* d'état
   déclenchait l'alerte : un LIVE en cours au lancement ne sonnait pas. C'est
   corrigé (`notify_on_start_if_live`, un rappel par LIVE toutes les 6 h).
   Tu peux le vérifier dans la fenêtre : la ligne est en **EN DIRECT**, mais
   sans alerte.
3. **Deux copies se disputent le fichier d'historique** — si tu as lancé
   `--check` et l'application en même temps, l'état a pu être écrit par
   erreur. Ferme tout, supprime `state.json` dans `C:\LiveAlert`, relance :
   les LIVE en cours seront re-signalés.

> Le fichier `livealert.log` (bouton **« Journal »**) indique toujours la
> dernière tentative : `envoyée via winotify`, `PowerShell code …`, ou
> `journal seulement (pas de notification système)`. C'est la première chose
> à lire.

### Un créateur est en direct sur TikTok, mais LiveAlert dit « hors ligne »

C'est un problème de **lecture de la page** par le programme (TikTok change
souvent son code). Depuis la version 1.4.0, LiveAlert demande un **second
avis** à l'API du site avant de conclure « hors ligne » : la plupart de ces
erreurs ont disparu.

S'il en reste, aide-moi à corriger en 30 secondes :

1. Sélectionne le créateur dans la liste.
2. Clique sur **« Diagnostic »**.
3. Clique sur **« Copier »** et colle le texte dans notre conversation.

Ce texte contient tout ce que TikTok répond à ta machine (code HTTP,
redirection, taille de la page, salle lue, avis de l'API). Avec ça, la
correction est précise au lieu d'être devinée.

### J'ai vu « EN DIRECT » mais aucune notification

Voir le point **2** ci-dessus. Depuis la version 1.1 :

- un LIVE **déjà en cours** au démarrage est signalé une fois ;
- un LIVE qui **commence** pendant que LiveAlert tourne est signalé
  immédiatement ;
- un même LIVE n'est **pas** re-signalé avant 6 h (réglable avec
  `alert_cooldown_hours`).

Si tu ne veux **que** les débuts de LIVE (aucune alerte pour ce qui tournait
déjà) : décoche « Me prévenir aussi des LIVE déjà en cours quand je lance
LiveAlert », en bas de la fenêtre. Le réglage s'applique au lancement suivant.

La commande `--check` (et `2-Diagnostic.bat`) **n'envoie aucune
notification** : c'est un test en console, il affiche seulement le résultat.

### La fenêtre affiche encore « EN DIRECT » alors que le LIVE est fini

Depuis la version **1.4.2**, la colonne **État** dit toujours *d'où vient*
l'information :

| Ce que tu lis | Ce que ça veut dire |
| --- | --- |
| `EN DIRECT` + « vérifié il y a 2 min » | c'est vrai, vérifié récemment |
| `à re-vérifier` | le dernier contrôle réussi date de plus de 15 min, ou TikTok ne répond plus : LiveAlert ne prétend pas que c'est encore vrai |
| `en attente` + « pas encore vérifié » | LiveAlert vient de démarrer (ou le tour n'est pas encore arrivé à ce pseudo) |
| `hors ligne` + « vérifié il y a 5 min » | contrôlé, rien en cours |
| `pas de réponse` | TikTok a refusé ou n'a pas répondu (page de contrôle, coupure). LiveAlert **n'en déduit pas** « hors ligne » : c'est un doute, pas une conclusion |

En haut, la ligne d'état donne l'avancement réel : **« vérification en cours :
12 sur 54 »** pendant un tour, et sinon **« prochain contrôle dans X min »**.
Elle ajoute **« dernier contrôle réussi il y a X »** si l'information commence
à dater. Un `EN DIRECT` n'est donc jamais affiché comme une vérité du passé :
au pire il passe à « à re-vérifier », et il redevient `EN DIRECT` au tour
suivant si le direct continue.

Astuce : le bouton **« Vérifier maintenant »** relance un tour tout de suite
et fait passer les lignes en « vérification en cours » une par une.

### Beaucoup de « pas de réponse » / « TikTok a refusé certains contrôles »

C'est le cas quand la liste est longue. TikTok ne répond plus à une adresse
qui enchaîne les demandes : il renvoie une petite page de contrôle
(1 500 octets au lieu de 100 000) au lieu de la fiche du créateur.

Depuis la version **1.4.3** :

- **un refus n'arrête plus tout le tour.** Le pseudo concerné est mis en
  « pas de réponse » et LiveAlert passe au suivant ;
- **le tour suivant reprend là où ça s'est arrêté** : les pseudos jamais
  contrôlés passent en premier, donc tout le monde finit par être vu ;
- **la pause entre deux pseudos s'allonge** avec le nombre de noms
  (≈ 1 s jusqu'à 20 noms, ≈ 2,6 s à 54 noms) ;
- **l'API web sert de secours** quand la page est filtrée : une petite
  requête JSON qui dit souvent ce que la page refuse de dire ;
- LiveAlert **n'invente pas** « hors ligne » quand la page est un écran de
  contrôle : la ligne reste en « pas de réponse » ou « à re-vérifier ».

Si presque toutes les lignes passent en « pas de réponse » en même temps,
c'est ton adresse IP qui est filtrée pendant un moment. Deux choses à faire :

1. **Réduire la liste** (20 à 30 créateurs) : c'est ce qui calme TikTok le
   plus vite, sans rien perdre en pratique.
2. **Attendre** : LiveAlert espace tout seul les tentatives (1 min, 2 min,
   4 min… jusqu'à 30 min) puis reprend normalement, sans redémarrer.

Le bouton **« Diagnostic »** sur une ligne en « pas de réponse » donne la
preuve : « Taille de la page : 1485 octets » + « Page de contrôle : oui »
veut dire que c'est TikTok qui refuse, pas LiveAlert qui rate.

### Rien ne se passe, aucun pseudo vérifié

- `channels.txt` est vide ou ne contient que des lignes `#`.
  → `2-Diagnostic.bat` puis la section « Liste lue ».
- Un pseudo mal écrit : il n'existe pas → ligne « hors ligne » en
  permanence. Vérifie sur `https://www.tiktok.com/@pseudo`.

### « TikTok refuse la requête » / icône orange / « BLOQUÉ »

TikTok limite les requêtes qui viennent de ton adresse IP. C'est temporaire.

1. **Ne fais rien** : le programme attend de 1 à 30 minutes, puis reprend.
2. Augmente `check_interval_seconds` à `300` (5 min).
3. Réduis le nombre de pseudos (30 au lieu de 80).
4. Solution radicale et efficace : un VPN gratuit (ProtonVPN, Windscribe)
   change ton adresse IP. À utiliser seulement si les blocages sont
   quotidiens.

### « TikTok demande une connexion » / `CONNEXION DEMANDÉE`

Cela arrive dans certains pays (Italie, Royaume-Uni, Hong Kong…) et pour
les LIVE réservés aux abonnés. Solution : donner à LiveAlert ta session
TikTok.

1. Dans Chrome, connecte-toi sur **tiktok.com**.
2. `F12` → onglet **Application** → **Cookies** → `https://www.tiktok.com`.
3. Copie la valeur de **`sessionid`** (ou `sessionid_ss`).
4. Dans `C:\LiveAlert`, crée un fichier **`cookies.json`** contenant :

```json
{
  "sessionid": "LA_VALEUR_COPIEE",
  "tt-target-idc": "useast2a"
}
```

5. Relance LiveAlert.

> ⚠️ Ce cookie vaut un mot de passe : ne le partage avec personne, ne le
> mets jamais sur GitHub. Il expire après quelques semaines — si le
> problème revient, recommence. En Côte d'Ivoire ce n'est normalement pas
> nécessaire.

### « LiveAlert tourne déjà »

Une copie est déjà lancée : cherche l'icône dans les icônes cachées
(clic droit → « **Ouvrir la fenêtre** »). Si tu ne la trouves pas, ouvre le
**Gestionnaire des tâches** (`Ctrl+Maj+Échap`), onglet « Détails », termine
`pythonw.exe`, puis relance.

### `LiveAlert.exe` ne s'ouvre pas / Windows le supprime

- **« Windows a protégé votre PC »** : clique sur « Informations
  complémentaires » → « Exécuter quand même ». Le programme n'est pas signé
  (un certificat coûte 300 €/an) : ce n'est pas un signe de danger.
- **Windows Defender le supprime ou le met en quarantaine** : c'est un faux
  positif classique des exécutables Python compactés. Ouvre « Sécurité
  Windows » → « Protection contre les virus » → « Historique des
  protections » → « Autoriser sur l'appareil ».
- **Rien ne se passe au double-clic** : ouvre le Gestionnaire des tâches
  (`Ctrl+Maj+Échap`), onglet « Détails » ; si `LiveAlert.exe` y est déjà,
  c'est qu'une copie tourne : regarde l'icône près de l'horloge.
- **Il s'ouvre puis se ferme aussitôt** : lance-le depuis une invite de
  commande pour lire l'erreur :
  ```
  cd C:\LiveAlert
  LiveAlert.exe --selftest
  notepad selftest.txt
  ```
  Le rapport indique ce qui manque (fenêtre, notifications, réseau).

### Le fichier `.bat` ne fait rien / se ferme aussitôt

Clic droit sur `2-Diagnostic.bat` → **« Modifier »** ne sert à rien : lance
plutôt `cmd` (menu Démarrer → tape `cmd`), puis :

```
cd C:\LiveAlert
".venv\Scripts\python.exe" LiveAlert.pyw --check
```

Tu verras le message d'erreur exact. Envoie-le si tu demandes de l'aide.

### Réinstaller proprement

Supprime le dossier **`.venv`** dans `C:\LiveAlert`, puis relance
`1-Installer.bat`.

---

## 11. Poids réel sur ton OptiPlex 780

| Moment | Mémoire | Processeur |
|---|---|---|
| Au repos (entre deux tours) | ~55–70 Mo | ~0 % |
| Pendant un tour de 80 pseudos | ~70–90 Mo | quelques % par rafale |
| Pendant une notification | + un pic de ~0,5 s | négligeable |

Sur un Core 2 Duo / 6 Go, c'est l'ordre de grandeur d'un onglet de
navigateur — sans le navigateur. Les requêtes sont espacées d'environ une
seconde pour ne pas saturer la connexion.

---

## 12. Comment ça marche (version courte)

1. Toutes les 3 minutes, pour chaque pseudo :
   **une seule requête** vers `https://www.tiktok.com/@pseudo/live`.
2. TikTok répond « redirection vers le profil » → **pas en direct**.
   Il répond une page de LIVE contenant les données du direct → **en direct**.
3. Si la page est ambiguë, une vérification de secours interroge l'API
   `webcast` de TikTok (`check_alive`), qui renvoie juste « vivant /
   pas vivant ».
4. Si TikTok bloque la lecture directe, le programme peut passer par le
   service **gratuit** tikrec.com (désactivable dans `config.json`).
5. Un créateur qui n'était pas en direct et qui l'est devient → **une**
   notification. Pas de rappel tant que ce même LIVE dure. Un nouveau
   LIVE plus tard → nouvelle notification.
6. Les états sont mémorisés dans `state.json` : redémarrer LiveAlert ne
   renvoie pas les alertes déjà reçues.

Depuis la version 1.1, un LIVE **déjà en cours au démarrage** est signalé une
fois (réglage `notify_on_start_if_live`), pour ne jamais laisser croire que la
surveillance est muette. Le même LIVE n'est pas re-signalé avant
`alert_cooldown_hours` heures.

Le code se lit dans `livealert/` : `gui.py` (la fenêtre), `detector.py`
(détection), `monitor.py` (boucle et alertes), `notifier.py` (toasts),
`tray.py` (icône), `settings.py` (réglages et lecture de `channels.txt`).

---

## 13. Désinstallation complète

1. Icône → **Quitter**.
2. Supprime le raccourci « LiveAlert TikTok » du Bureau et du dossier
   `shell:startup`.
3. Supprime le dossier **`C:\LiveAlert`**.

C'est tout : rien n'est écrit ailleurs (pas de registre, pas de service
Windows, pas de tâche planifiée).

---

## 14. Si un jour ça ne détecte plus rien

TikTok change régulièrement ses pages. Une commande de diagnostic détaillé
existe : dans une fenêtre `cmd` :

```
cd C:\LiveAlert
".venv\Scripts\python.exe" LiveAlert.pyw --probe @un_pseudo
```

Exemple de réponse :

```
=== @un_pseudo ===
  URL          : https://www.tiktok.com/@un_pseudo/live
  HTTP         : 200
  Taille page  : 184213 octets
  Données LIVE : oui
  Page de vérif: non
  'roomId'     : oui
  Salle lue    : room_id=7461234567890123456 status=2
  check_alive  : True
```

- `Données LIVE : non` + `HTTP : 200` → TikTok a changé la page : la lecture
  est à réajuster dans `livealert/detector.py` (`parse_live_room()`).
- `Page de vérif : oui` ou `HTTP : 403` → blocage temporaire, pas un bug :
  attends, ou change d'adresse IP.
- Envoie ces lignes (sans ton pseudo si tu veux) pour obtenir de l'aide.

Le programme est écrit pour être facile à réparer : `parse_live_room()`
lit les données du direct, `alive_by_room_id()` interroge l'API de secours.
Les tests (`tests/test_live_alert_*.py`) montrent les formats de page
attendus — un exemple concret de page de LIVE suffit à réajuster la lecture.
