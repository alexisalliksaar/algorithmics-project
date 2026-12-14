from codenames.experiment import (
    ConnectedReport,
    ConnectedTurn,
    format_connected,
    format_factor_analysis,
    format_summary,
    run_connected_experiment,
    run_experiment,
    run_factor_analysis,
)
from codenames.score import NON_FRIENDLY_FACTORS, non_friendly_penalties
from codenames.search import BoardLink, ScoredClue
from tests.factories import theme_graph


def test_experiment_poster_numbers_match_the_rows():
    report = run_experiment(theme_graph(), seeds=range(20))
    assert len(report.turns) == 20
    avoided = sum(
        1
        for turn in report.turns
        if turn.greedy_clue is not None
        and turn.searched_clue is not None
        and turn.greedy_touches_assassin
        and not turn.searched_touches_assassin
    )
    covered = sum(1 for turn in report.turns if turn.searched_friendly >= 2)
    assert report.greedy_hits_assassin_searched_does_not == avoided
    assert report.searched_covers_at_least_two == covered
    again = run_experiment(theme_graph(), seeds=range(20))
    assert [turn.searched_clue for turn in again.turns] == [turn.searched_clue for turn in report.turns]
    assert [turn.greedy_clue for turn in again.turns] == [turn.greedy_clue for turn in report.turns]
    text = format_summary(report)
    assert "Boards where the greedy clue touches the assassin" in text
    assert "at least two friendly words" in text
    rows = run_factor_analysis(theme_graph(), seeds=range(4))
    assert [row.factor for row in rows] == list(NON_FRIENDLY_FACTORS)
    assert all(row.boards == 4 for row in rows)
    text = format_factor_analysis(rows)
    assert "Neutral costs x, enemy costs 2x, assassin costs 10x." in text
    assert "differs" in text
    assert "mean k" in text
    capped = run_experiment(theme_graph(), seeds=range(2), weight_cap=5)
    assert capped.weight_cap == 5
    assert "at most 5" in format_summary(capped)
    assert len(run_factor_analysis(theme_graph(), seeds=range(2), weight_cap=5)) == len(NON_FRIENDLY_FACTORS)
    assert non_friendly_penalties(0.5).assassin == 5
    assert non_friendly_penalties(0.5).enemy == 1
    assert non_friendly_penalties(0.5).neutral == 0.5


def test_connected_experiment_keeps_seven_themes():
    report = run_connected_experiment(theme_graph(), seeds=range(4))
    assert len(report.turns) == 4
    assert all(len(turn.themes) == 7 for turn in report.turns)
    again = run_connected_experiment(theme_graph(), seeds=range(4))
    assert [turn.themes for turn in again.turns] == [turn.themes for turn in report.turns]


def test_format_connected_shows_sums_and_danger_weights():
    clue = ScoredClue(
        word="pet",
        k=2,
        score=1,
        friendly_sum=4,
        assassin_penalty=10,
        enemy_penalty=2,
        neutral_penalty=0.5,
        counted_friendly=("dog", "cat"),
        links=(
            BoardLink("dog", 2, "RelatedTo", "friendly"),
            BoardLink("cat", 2, "RelatedTo", "friendly"),
            BoardLink("snake", 2, "RelatedTo", "assassin"),
            BoardLink("wolf", 1, "RelatedTo", "enemy"),
            BoardLink("rain", 0.5, "RelatedTo", "neutral"),
        ),
    )
    report = ConnectedReport(7, (ConnectedTurn(0, ("animals", "food"), clue, clue),))
    text = format_connected(report)
    assert "sum 4" in text
    assert "dog (2 *)" in text
    assert "cat (2 *)" in text
    assert "snake (2)" in text
    assert "wolf (1)" in text
    assert "rain (0.5)" in text
    assert "assassin" in text
    assert "enemy" in text
    assert "neutral" in text


def test_format_connected_shows_a_capped_weight():
    clue = ScoredClue(
        word="baseball",
        k=1,
        score=5,
        friendly_sum=5,
        assassin_penalty=0,
        enemy_penalty=0,
        neutral_penalty=0,
        counted_friendly=("sport",),
        links=(BoardLink("sport", 22.891, "RelatedTo", "friendly"),),
    )
    report = ConnectedReport(7, (ConnectedTurn(0, ("sport",), clue, clue),), weight_cap=5)
    text = format_connected(report)
    assert "at most 5" in text
    assert "sum 5" in text
    assert "sport (5 from 22.891 *)" in text
    assert "k distribution" in text
    assert "Greedy clues with a neighbor of that role:" in text
    assert "assassin  0 / 1" in text
