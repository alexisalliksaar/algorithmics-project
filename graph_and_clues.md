# How the graph is built and how clues are chosen

Search reads the play graph in `data/graph.json`. A clue is a word from that graph that is not on the board, together with a count `k` of friendly cards. The scan scores every such word and every legal count, then keeps the winner. It is one pass over the candidates and their neighbor lists. The searched clue and the greedy clue are that same pass. The searched clue counts a friendly neighbor only when it is strictly heavier than the heaviest enemy edge and at least three times the heaviest assassin edge, then subtracts a penalty for every assassin, enemy, and neutral neighbor. The greedy clue sets those penalties to zero and may count any friendly neighbor.

## The lexicon

`data/lexicon.json` holds 140 English lemmas in 14 themes of 10 words: animals, kitchen, weather, school, music, travel, sport, clothes, home, nature, transport, body, food, and work. Each entry is a lemma, a part of speech, and a short gloss. These are the only words that can be dealt onto a board. Every other node is an extra word that can be given as a clue.

`python scripts/build_graph.py` rebuilds the graph when the lexicon changes. It downloads the ConceptNet 5.7 assertions file into `data/conceptnet/` if that file is not already there, then streams it once.

## Which ConceptNet edges are kept

An assertion is kept only when all of the following hold:

- The relation is one of RelatedTo, IsA, PartOf, HasA, UsedFor, AtLocation, CapableOf, Synonym, SimilarTo, MadeOf, HasProperty, Causes, Desires, or CreatedBy. Antonyms, etymology, inflection, and external links are dropped.
- Both endpoints are single English words: the URI is `/c/en/…`, the term is at least two letters, and it contains only ASCII letters. Phrases and other languages are dropped.
- At least one endpoint is a lexicon lemma. Two words outside the lexicon are never linked to each other.
- The assertion metadata has a positive `weight`.

For each unordered pair the builder keeps one edge: the largest weight. If two assertions tie on weight, the relation name that sorts first is kept. The stored graph is undirected. If the same pair is recorded twice while the graph is assembled, the higher weight wins again.

## Extra words

Every lexicon lemma becomes a node, marked as inside the lexicon. An edge between two lexicon words is kept at any positive weight.

A word outside the lexicon is kept only when it has two links of weight at least 1 into the lexicon. Its theme is the lexicon theme that accounts for at least two thirds of the weight on those links. If no theme reaches that share, the word is labeled `bridge`. Once the word is kept, every one of its links into the lexicon is stored, including links lighter than 1.

If a theme would otherwise have an isolated lexicon word or no edge inside the theme, that theme is rebuilt with the extra-word floor lowered to any positive weight. The uncut result, including those extra words, is written to `data/graph_conceptnet_full.json`.

## The play graph

The play graph is the uncut graph after one more cut. An extra word stays only when two of its edges weigh at least 2. Every lexicon word stays. Edges among the words that remain stay too, including edges lighter than 2. The result is `data/graph.json`.

The builder then checks that no lexicon word is isolated, that every theme except `bridge` has an internal edge, and that at least one edge crosses themes. `graph_comparison.md` records the size of this graph next to the uncut ConceptNet graph and the older Estonian WordNet graph. Search does not read the WordNet file.

Neighbor lists are sorted by weight, heaviest first, then by the lemma.

## A board

The game and the experiment draw 25 lexicon words at random from the ten most connected themes: animals, body, clothes, food, home, kitchen, music, nature, school, and weather. A theme may contribute several cards or none. The same seed rebuilds the same board. Each edge contributes at most 5 to the score. The graph still stores the ConceptNet weight.

Roles follow the opening side of Codenames: 9 friendly agents, 8 enemy agents, 7 neutral bystanders, and 1 assassin.

## What counts as a clue

A candidate is any word in the play graph that is not one of the 25 board words. That includes lexicon words that were not dealt and extra words, including bridge words. For each candidate the scan keeps only the neighbors that sit on the board and groups those neighbors by role.

The count `k` is 1, 2, or 3. The pair `(clue, k)` is legal when the clue has at least `k` friendly neighbors it is allowed to count. The greedy scan may count any friendly neighbor. The searched scan counts a friendly neighbor only when its weight is strictly above the heaviest enemy link and at least three times the heaviest assassin link. A clue that would have said 3 then says 2 when the third friendly weight is 0.5, an enemy weighs 1, and the other two friendly weights are above 1. The same drop happens when the third friendly weight is below three times the assassin. A smaller `k` can be legal when a larger one is not.

## The score

The `k` friendly neighbors of largest weight are the words the clue counts. Their weights are the friendly sum. Every assassin, enemy, and neutral neighbor is then charged, not only the heaviest ones:

```
score = friendly sum
        − (assassin factor × sum of weights to assassin neighbors)
        − (enemy factor × sum of weights to enemy neighbors)
        − (neutral factor × sum of weights to neutral neighbors)
```

The baseline is the non-friendly factor x = 1. A neutral edge costs x, an enemy costs 2x, and the assassin costs 10x, so the factors are 1, 2, and 10. One assassin edge of weight `w` therefore costs `10w`. An enemy edge costs twice a friendly edge of the same weight. A neutral edge costs its own weight. The comparison halves x from 1. The greedy clue is the same scan with x = 0.

The cap of 5 limits each edge before it is added to a sum or a penalty. The neighbor list still shows the original ConceptNet weight.

The winner is the legal pair with the highest score. A tie goes to the smaller `k`, then to the earlier lemma in case-insensitive alphabetical order.

## The searched clue

The searched clue is that winner under the factors above, after dropping any friendly word that does not outweigh the heaviest enemy, or that is below three times the heaviest assassin. The clue that is given is the word and the count `k`: the field operative is asked for `k` cards. The explanation is the neighbor list, grouped into friendly, enemy, neutral, and assassin. A star marks each friendly word that entered the friendly sum. The arithmetic line is the friendly sum, the three penalties, and the score.

If the clue touches the assassin, the assassin penalty is large enough that some other legal pair usually ranks higher. The same pressure, weaker, pushes the clue off enemy cards and, more weakly still, off neutral cards. The clue can still touch those cards when the friendly sum is large enough to pay for them.

## The greedy clue

The greedy clue is the same scan with every factor set to 0. The score is the friendly sum alone, so the winner is the legal pair whose `k` heaviest friendly edges weigh the most. A pair that covers two heavy friendly cards can beat a pair that covers three light ones. After the pick, the neighbor list is still filled in, so the assassin, enemy, and neutral cards that clue touches are visible even though they did not change the score.

Because the penalties are zero, a greedy clue often points at dangerous cards that the searched clue has paid to avoid. On a board where both clues exist, the comparison is whether the greedy clue is adjacent to the assassin and the searched clue is not, and whether the searched clue still covers at least two friendly words.
