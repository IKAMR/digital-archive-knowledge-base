# Inspected source snapshots

The source structure was inspected on 2026-12-01. These are the reference revisions to reproduce the first catalogue. The bootstrap records the actual checkout revision and SHA-256 of each consumed file. It does not automatically fetch, switch or verify a repository against these pins; the operator should use clean, reviewed checkouts.

| Repository | Branch | Commit |
|---|---|---|
| https://github.com/nationalarchives/pronom | develop | fc9cb4b2620cb2624eacac382bae602f69156b4a |
| https://github.com/IKAMR/pronom | develop | fc9cb4b2620cb2624eacac382bae602f69156b4a |
| https://github.com/IKAMR/data-workflow-manager | dev-0.2.7-alpha | b768eb84a618cfe0fefb6d1119958e5ee6251688 |
| https://github.com/IKAMR/digital-archive-workflow | main | 8d28e312e1e38af8cb93bfe05cecef11e09af34f |

The inspected PRONOM tree contains 2,571 format JSON files under signatures/fmt and signatures/x-fmt. The Noark metadata XSDs have 158 exact metadata identifiers in v3.1, 158 in v4.0 and 159 in v5.0. DWM's current partial metadata registries contain 9, 9 and 23 entries respectively; requirement registries contain 0, 0 and 6 entries. DWM has 60 XPath catalogue tests and 54 Arkade 5 catalogue entries. The reference catalogue is not proof of complete normative coverage. A Git checkout of the three reference repositories is required for the first actual catalogue generation; the supplied ZIP does not contain their full contents.

PRONOM upstream is the primary source; IKAMR/pronom is a fallback of the identical inspected commit. A later fork revision must not be assumed equivalent. The external source license must be checked before publishing a generated copy.
