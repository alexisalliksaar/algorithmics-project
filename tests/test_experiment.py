from codenames.experiment import format_summary, run_experiment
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
