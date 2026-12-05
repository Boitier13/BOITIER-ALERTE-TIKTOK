# LiveAlert TikTok — mode d'emploi

Une petite icône près de l'horloge. Quand un créateur que tu surveilles
passe en LIVE sur TikTok, une **notification Windows** apparaît. Rien
d'autre : **aucun enregistrement**, aucune vidéo téléchargée.

> Ce programme est indépendant du reste du dépôt. Tu peux ignorer
> complètement l'outil d'enregistrement fourni à la racine.

---

## 1. Ce que ça fait (et ce que ça ne fait pas)

| ✅ Fait | ❌ Ne fait pas |
|---|---|
| Surveille en continu jusqu'à **50 pseudos** choisis par toi | N'enregistre pas les LIVE |
| Notification Windows + son quand un créateur passe en direct | Ne demande aucune clé, aucun abonnement |
| Clic sur la notification = le LIVE s'ouvre dans le navigateur | Ne se connecte pas à ton compte (sauf si tu ajoutes tes cookies) |
| Tourne en arrière-plan, icône dans les icônes cachées | Ne consomme quasiment rien (voir § 11) |
| Relit `channels.txt` tout seul : pas besoin de redémarrer | Ne marche pas si l'ordinateur est éteint (évidemment) |

**Délai normal de détection : moins de 3 minutes.** Un LIVE qui commence et
finit en moins de 3 minutes peut passer inaperçu : c'est le compromis pour
ne pas faire griller ton adresse IP par TikTok.

---

## 2. Ce qu'il te faut

- Windows 10 (ou 11), 64 bits — ton Dell OptiPlex 780 convient.
- **Python 3.11, 3.12 ou 3.13** (gratuit, installé une seule fois).
- Une connexion Internet.
- Environ 60 Mo de mémoire utilisée quand le programme tourne.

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

Il ne se passe… rien de visible, et c'est normal :

- une **petite icône verte** apparaît près de l'horloge, dans la zone des
  **icônes cachées** (clique sur la flèche `^` à côté de l'horloge) ;
- au premier lancement, `channels.txt` s'ouvre dans le Bloc-notes pour que
  tu puisses y mettre tes pseudos (étape 5).

Pour garder l'icône toujours visible : clic sur `^`, puis **glisse l'icône
vers la barre des tâches** ; ou clic droit sur la barre des tâches →
« Paramètres de la barre des tâches » → « Autres icônes de la zone de
notification » → active **LiveAlert TikTok**.

### Étape 5 — Ajouter tes pseudos

Trois façons, au choix :

- **Menu de l'icône → « Ouvrir la liste des pseudos »** : écris un pseudo par
  ligne, enregistre (`Ctrl+S`), c'est tout. **Inutile de redémarrer** :
  LiveAlert relit le fichier au tour suivant (ou clic droit → « Vérifier
  maintenant » pour ne pas attendre).
- **Glisser-déposer un fichier** sur `5-Ajouter-depuis-un-fichier.bat`
  (page TikTok copiée, export JSON, simple liste).
- **En vrac dans `channels.txt`** : colle n'importe quel texte, le programme
  ne garde que les pseudos et ignore les doublons.

Les trois écritures fonctionnent dans `channels.txt` :

```
charlidamelio
@tiktok
https://www.tiktok.com/@un_autre_pseudo
```

> **Maximum 50 pseudos.** Au-delà, les suivants sont ignorés (le journal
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
6. Colle dans un fichier texte (Bloc-notes → `Ctrl+V` → enregistrer sous
   `mes-abonnements.txt` dans `C:\LiveAlert`).
7. **Glisse ce fichier sur `4-Voir-ma-liste.bat`** pour l'afficher, puis sur
   `5-Ajouter-depuis-un-fichier.bat` si tu veux tout garder.

> Tu peux aussi coller directement dans `channels.txt` (menu de l'icône →
> « Ouvrir la liste des pseudos »). Le programme ignore les noms d'affichage,
> la mise en page et les doublons.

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
> propre compte sont ignorés, pour ne pas gaspiller les 50 places.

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
| `La liste est déjà pleine` | 50 pseudos maximum | Retire des lignes de `channels.txt` |
| Le glisser-déposer ne fait rien | Windows bloque parfois le dépôt sur un `.bat` | Colle directement dans `channels.txt` (méthode C) |
| Uniquement des abonnés trouvés | Mauvais fichier / export sans la liste d'abonnements | Recoche « Profil et paramètres » et redemande l'export, ou utilise la méthode A |

> **Conseil de sélection** : garde en priorité les créateurs qui font des
> LIVE souvent. 50 places suffisent largement ; au-delà, la limite existe
> pour que TikTok ne bloque pas ton adresse IP.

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
| *(ligne du haut)* | État : nombre de pseudos et qui est en direct |
| **En direct** → *Ouvrir @pseudo* | Ouvre le LIVE dans ton navigateur |
| **Vérifier maintenant** | Force un contrôle immédiat |
| **Ouvrir la liste des pseudos** | Ouvre `channels.txt` dans le Bloc-notes |
| **Ouvrir le journal** | Ouvre `livealert.log` (historique technique) |
| **Ouvrir les réglages** | Ouvre `config.json` (voir § 8) |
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
| `channels.txt` | **Tes pseudos** (1 par ligne, max 50) | ✅ oui |
| `config.json` | Réglages (rythme, son, etc.) | si besoin |
| `livealert.log` | Journal : ce qui a été vérifié, alertes, erreurs | non (lecture) |
| `state.json` | Mémoire des LIVE déjà signalés (évite les doublons) | non |
| `cookies.json` | Facultatif : aide si TikTok demande une connexion | voir § 10 |
| `.venv\` | Les bibliothèques Python installées | ne pas toucher |
| `2-Diagnostic.bat` | Test des notifications + vérification unique | à lancer |
| `4-Voir-ma-liste.bat` | Affiche les pseudos d'un fichier, **sans rien modifier** | § 4 |
| `5-Ajouter-depuis-un-fichier.bat` | Ajoute les pseudos d'un fichier (glisser-déposer) | § 4 |
| *(avancé)* `--probe @pseudo` | Diagnostic détaillé de la réponse TikTok | si problème |
| `3-Creer-les-raccourcis.vbs` | (Re)crée les raccourcis Bureau / démarrage | au besoin |

---

## 8. Réglages (`config.json`)

Ouvre-le avec le menu « Ouvrir les réglages », modifie, enregistre, puis
**quitte et relance** LiveAlert (icône → Quitter, puis raccourci du Bureau).

```json
{
  "check_interval_seconds": 180,
  "max_channels": 50,
  "region": "CH",
  "confirm_with_webcast": true,
  "use_tikrec_fallback": true,
  "open_live_on_click": true,
  "notification_sound": true,
  "request_delay_seconds": 0.9,
  "request_delay_jitter_seconds": 0.8,
  "waf_max_backoff_seconds": 1800
}
```

| Réglage | Signification | Conseil |
|---|---|---|
| `check_interval_seconds` | Secondes entre deux tours complets | 180 (3 min) = bon équilibre. Ne descends pas sous 120. |
| `max_channels` | Nombre max de pseudos | 50 |
| `region` | Région envoyée à TikTok pour une vérification de secours | laisse `CH` |
| `confirm_with_webcast` | Double-vérifie quand la page est ambiguë | `true` (évite les fausses alertes) |
| `use_tikrec_fallback` | Utilise le service gratuit tikrec.com **seulement** si la lecture directe échoue | `true` ; `false` = 100 % sans tiers |
| `open_live_on_click` | Clic sur la notification = ouvre le LIVE | `true` |
| `notification_sound` | Son Windows avec la notification | `true` |
| `request_delay_seconds` / `..._jitter_seconds` | Pause (aléatoire) entre deux pseudos | laisse tel quel : c'est ce qui évite le blocage |
| `waf_max_backoff_seconds` | Attente maximum si TikTok bloque | 1800 (30 min) |

> Le programme impose lui-même un rythme minimum : avec 50 pseudos, un tour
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

1. Lance `2-Diagnostic.bat` : le test dit tout de suite si Windows accepte
   les notifications.
2. **Assistance à la concentration / Ne pas déranger** (Windows 10) :
   Paramètres → Système → **Assistance à la concentration** →
   « Désactivée » (ou ajoute LiveAlert dans les exceptions).
3. Paramètres → Système → **Notifications et actions** : notifications
   **activées**, et « LiveAlert TikTok » autorisé dans la liste.
4. Mode **Ne pas déranger** du bureau (icône lune dans le centre de
   notifications) : à désactiver.

### Rien ne se passe, aucun pseudo vérifié

- `channels.txt` est vide ou ne contient que des lignes `#`.
  → `2-Diagnostic.bat` puis la section « Liste lue ».
- Un pseudo mal écrit : il n'existe pas → ligne « hors ligne » en
  permanence. Vérifie sur `https://www.tiktok.com/@pseudo`.

### « TikTok refuse la requête » / icône orange / « BLOQUÉ »

TikTok limite les requêtes qui viennent de ton adresse IP. C'est temporaire.

1. **Ne fais rien** : le programme attend de 1 à 30 minutes, puis reprend.
2. Augmente `check_interval_seconds` à `300` (5 min).
3. Réduis le nombre de pseudos (30 au lieu de 50).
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

Une copie est déjà lancée : cherche l'icône dans les icônes cachées. Sinon,
redémarre l'ordinateur (une copie fantôme s'en va).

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
| Pendant un tour de 50 pseudos | ~70–90 Mo | quelques % par rafale |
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

Le code se lit dans `livealert/` : `detector.py` (détection), `monitor.py`
(boucle et alertes), `notifier.py` (toasts), `tray.py` (icône),
`settings.py` (réglages et lecture de `channels.txt`).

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
