# Graph comparison

The same counts are taken from each graph. The Estonian graph is the WordNet graph archived in `data/graph_estonian_wordnet.json`. The uncut ConceptNet graph is `data/graph_conceptnet_full.json`. The play graph is `data/graph.json`: an extra word is kept only when two of its edges weigh at least 2.

## Summary

| Metric | Estonian WordNet | ConceptNet full | ConceptNet floor 2 |
| --- | ---: | ---: | ---: |
| nodes | 140 | 4749 | 724 |
| edges | 239 | 16626 | 4755 |
| themes | 14 | 15 | 15 |
| lexicon nodes | 140 | 140 | 140 |
| extra nodes | 0 | 4609 | 584 |
| cross-theme edges | 16 | 11944 | 3685 |
| degree min | 1 | 2 | 2 |
| degree median | 2 | 2 | 7 |
| degree mean | 3.4143 | 7.0019 | 13.1354 |
| degree max | 11 | 497 | 141 |
| isolates | 0 | 0 | 0 |
| components | 5 | 1 | 1 |
| weight min | 1 | 0.1 | 0.1 |
| weight median | 2 | 1 | 1 |
| weight mean | 1.7322 | 1.2618 | 1.7995 |
| weight max | 3 | 22.891 | 22.891 |
| density | 0.0246 | 0.0015 | 0.0182 |
| nodes with degree at least 2 | 124 | 4749 | 724 |

## Estonian WordNet

- Nodes: 140 (140 lexicon, 0 outside the lexicon)
- Edges: 239
- Themes: 14
- Cross-theme edges: 16
- Degree min / median / mean / max: 1 / 2 / 3.4143 / 11
- Isolates: 0
- Components: 5
- Weight min / median / mean / max: 1 / 2 / 1.7322 / 3
- Density: 0.0246
- Nodes with degree at least 2: 124

### Edges by relation

- hand: 152
- cohyponym: 49
- hypernym: 32
- synonym: 2
- holo_part: 1
- holo_substance: 1
- holonym: 1
- involved_agent: 1

### Themes

- ilm: 10 words, 17 internal edges
- keha: 10 words, 14 internal edges
- kodu: 10 words, 12 internal edges
- kool: 10 words, 13 internal edges
- köök: 10 words, 18 internal edges
- loodus: 10 words, 13 internal edges
- loomad: 10 words, 25 internal edges
- muusika: 10 words, 12 internal edges
- reis: 10 words, 12 internal edges
- riided: 10 words, 26 internal edges
- sport: 10 words, 17 internal edges
- toit: 10 words, 16 internal edges
- transport: 10 words, 15 internal edges
- töö: 10 words, 13 internal edges

## ConceptNet full

- Nodes: 4749 (140 lexicon, 4609 outside the lexicon)
- Edges: 16626
- Themes: 15
- Cross-theme edges: 11944
- Degree min / median / mean / max: 2 / 2 / 7.0019 / 497
- Isolates: 0
- Components: 1
- Weight min / median / mean / max: 0.1 / 1 / 1.2618 / 22.891
- Density: 0.0015
- Nodes with degree at least 2: 4749

### Edges by relation

- RelatedTo: 12373
- AtLocation: 1725
- IsA: 1286
- UsedFor: 367
- Synonym: 329
- PartOf: 250
- HasProperty: 80
- HasA: 75
- CapableOf: 57
- Desires: 36
- MadeOf: 24
- Causes: 12
- SimilarTo: 7
- CreatedBy: 5

### Themes

- animals: 210 words, 483 internal edges
- body: 203 words, 454 internal edges
- bridge: 2659 words, 0 internal edges
- clothes: 113 words, 286 internal edges
- food: 259 words, 612 internal edges
- home: 209 words, 507 internal edges
- kitchen: 96 words, 213 internal edges
- music: 150 words, 335 internal edges
- nature: 219 words, 450 internal edges
- school: 114 words, 247 internal edges
- sport: 98 words, 190 internal edges
- transport: 143 words, 310 internal edges
- travel: 51 words, 76 internal edges
- weather: 131 words, 331 internal edges
- work: 94 words, 188 internal edges

## ConceptNet floor 2

- Nodes: 724 (140 lexicon, 584 outside the lexicon)
- Edges: 4755
- Themes: 15
- Cross-theme edges: 3685
- Degree min / median / mean / max: 2 / 7 / 13.1354 / 141
- Isolates: 0
- Components: 1
- Weight min / median / mean / max: 0.1 / 1 / 1.7995 / 22.891
- Density: 0.0182
- Nodes with degree at least 2: 724

### Edges by relation

- RelatedTo: 2918
- AtLocation: 855
- IsA: 428
- UsedFor: 179
- Synonym: 128
- PartOf: 120
- HasA: 31
- HasProperty: 29
- CapableOf: 24
- Desires: 24
- MadeOf: 15
- Causes: 3
- SimilarTo: 1

### Themes

- animals: 34 words, 99 internal edges
- body: 33 words, 111 internal edges
- bridge: 356 words, 0 internal edges
- clothes: 29 words, 108 internal edges
- food: 30 words, 93 internal edges
- home: 48 words, 153 internal edges
- kitchen: 22 words, 66 internal edges
- music: 23 words, 71 internal edges
- nature: 28 words, 68 internal edges
- school: 27 words, 80 internal edges
- sport: 16 words, 30 internal edges
- transport: 22 words, 59 internal edges
- travel: 13 words, 11 internal edges
- weather: 23 words, 74 internal edges
- work: 20 words, 47 internal edges

## Delta

- The floor-2 play graph has 724 nodes against 140 in the Estonian graph, 584 of them outside the lexicon.
- It has 4755 edges against 239, and 3685 cross-theme edges against 16.
- Against the uncut ConceptNet graph, the floor drops 4749 nodes to 724 and 16626 edges to 4755.
- Mean degree is 13.1354. Density is 0.0182. The heaviest edge weighs 22.891.
