# What each check finding means

| Finding | Meaning | Typical fix |
|---|---|---|
| `EDGE a through b` | arrow `a` passes over shape `b` | move a shape, or anchor the arrow to another side |
| `DIAG` | an arrow segment is diagonal | give exact exit/entry sides, or align the shapes |
| `MANYBEND` | more than one bend (Z-shape) | align the two shapes |
| `LBL` | a line runs through a label | move the label with its offset, or the line |
| `SHP` | a label sits on a shape | move the label |
| `OVERLAP` | two shapes overlap | move one |
| `GAP` | shapes closer than `minShapeGap` | `shift.py` to open space |
| `SHORT` | arrow start/end piece shorter than the limit | `shift.py` to lengthen it |
| `JOG` | tiny sideways step in an arrow | align the shapes (`dbfix.py` for database arrows) |
| `CROWD` | two labels stacked too close | space the shapes apart |
| `FIT` | text does not fit its shape | enlarge the shape or shorten the text |
| `EXITS` | a diamond has other than 2 exits | chain two diamonds |
| `NOLABEL` | the two exits are not Yes / No | label them |
| `EOVER` | two different arrows run on top of each other | separate, or merge on purpose into a T |
| `GRAZE` | an arrow runs along a shape's border | move it off the border |
| `EMPTY` | a shape with no text | add text or delete it |
| `DANGLING` | an arrow with a loose end | connect it |
| `BIDIR` | two arrows between the same shapes in opposite directions (not databases) | use one arrow unless a two-way flow is intended |
| `DUP` | identical arrows | delete one |

Ignored automatically: edges matching `loopbackIdPattern`, request/response pairs around cylinders, shapes with a `legendIdPrefixes` id.
