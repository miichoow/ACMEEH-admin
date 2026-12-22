# Utiliser des noms à la place des UUID dans acmeeh-admin

- **Date** : 2026-12-22
- **Statut** : approuvé le 2026-12-22
- **Projet touché** : ACMEEH-admin uniquement. ACMEEH ne change pas.

## 1. Contexte

Les routes de l'API admin d'ACMEEH n'acceptent que des UUID (`/eab/<uuid:cred_id>`), et la CLI
les demande donc à l'opérateur. Or presque tous ces objets ont un nom unique, déjà renvoyé par
les listes de l'API. acmeeh-admin peut faire la correspondance lui-même.

## 2. Correspondances

| Objet | Noms acceptés | Unicité dans `schema.sql` | Requête |
|---|---|---|---|
| EAB | `kid` | `UNIQUE` | `GET /eab` |
| Identifier | domaine ou IP | `UNIQUE (identifier_type, identifier_value)` | `GET /allowed-identifiers` |
| Profil CSR | `name` | `UNIQUE` | `GET /csr-profiles` |
| Utilisateur admin | `username` | `UNIQUE` | `GET /users` |
| Compte ACME | `jwk_thumbprint` | index unique | toutes les pages de `GET /accounts` |
| Compte ACME | `kid` de son EAB | **non unique** | `GET /accounts?eab_kid=…` |

L'email d'un utilisateur n'est pas unique et n'est pas accepté. Les certificats s'adressent déjà
par numéro de série ou fingerprint : rien à faire.

## 3. Règles de résolution

1. **UUID** : une valeur de la forme `8-4-4-4-12` hexadécimale est renvoyée telle quelle, sans
   requête. Un kid ou un nom qui a cette forme est donc pris pour un ID ; l'objet reste
   accessible par son propre UUID.
2. **Valeur vide, `.` ou `..`** : refusée avant toute requête, comme aujourd'hui.
3. **Autre valeur** : comparaison exacte, sensible à la casse, jamais partielle.
4. **Zéro ou plusieurs résultats** : erreur `AcmeehLookupError`. La CLI l'affiche et sort avec le
   code 1, sans rien modifier.

### Identifiers

La valeur est mise sous la forme que le serveur enregistre :

- domaine : minuscules, un point final retiré, labels Unicode convertis en `xn--` (UTS #46) ;
- IP : forme canonique (`2001:DB8:0::1` devient `2001:db8::1`).

Le type est déduit : une IP valide est de type `ip`, le reste de type `dns`. Le serveur refuse une
IP de type `dns`, il n'y a donc pas d'ambiguïté. Un préfixe `dns:` ou `ip:` impose le type.
`example.com` et `*.example.com` sont deux identifiers distincts.

### Comptes ACME

- Le kid est accepté s'il correspond à **un seul compte, tous statuts confondus**. Sinon l'erreur
  liste l'UUID, le statut et la date de création de chaque compte.
- Le client revérifie `eab_kid` sur chaque ligne reçue : si un serveur ignorait le filtre, un
  compte sans rapport ne serait pas choisi.
- La liste complète n'est lue que si la valeur a la forme d'un thumbprint (43 caractères
  base64url). Si un kid et un thumbprint désignent deux comptes différents, c'est une ambiguïté.

## 4. Architecture

- `_resolver.py` : classe `Resolver`, exposée par `client.resolve`, avec les méthodes `eab`,
  `identifier`, `profile`, `user` et `account`. Chacune prend une chaîne et renvoie l'UUID.
- `AcmeehLookupError` hérite de `AcmeehInvalidArgumentError`, que `@handle_errors` traite déjà.
- Les méthodes des ressources (`client.eab.get(uuid)`…) ne changent pas : aucune requête cachée
  pour les utilisateurs de la bibliothèque.
- Chaque commande résout ses arguments avant sa première action.
- `idna` devient une dépendance déclarée. Elle est déjà installée par `requests`.

## 5. Commandes concernées

- **Arguments** : tous ceux qui prennent un UUID dans `eab`, `identifiers`, `profiles`, `users` et
  `accounts`. L'aide affiche `EAB`, `IDENTIFIER`, `PROFILE`, `USER` ou `ACCOUNT`.
- **Filtres** : `audit list|export --user-id`, `certificates search --account-id`, et la clé
  `account_id` du filtre JSON de `certificates bulk-revoke`. Pour ce dernier, l'aperçu et la
  révocation utilisent le même UUID déjà résolu.

## 6. Conséquences

- **Requête en plus** : un nom coûte une requête de liste. Un UUID ne coûte rien.
- **Droits** : lister les EAB et les identifiers demande le rôle `admin`, comme les commandes
  concernées. Les listes d'utilisateurs, de profils et de comptes sont ouvertes au rôle `auditor`.
- **Changement de comportement** : un filtre vide (`--user-id ""`, `--account-id ""`,
  `"account_id": ""`) devient une erreur, alors que le serveur l'ignorait.
- **Message d'erreur** : un ID inexistant qui n'a pas la forme d'un UUID donne « No … matches »
  au lieu d'un 404 du serveur.

## 7. Tests

- Résolveur : requêtes HTTP simulées avec `responses`, pour chaque règle de la section 3.
- CLI : chaque commande reçoit des noms et doit envoyer les UUID ; une ambiguïté ne doit déclencher
  aucune révocation.

## 8. Hors périmètre

- Modification d'ACMEEH, recherche partielle, complétion shell, cache des listes.
- Affichage des noms à la place des UUID dans les tableaux de sortie.
