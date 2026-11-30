from browser_agent.catalog import rank_results


def test_security_release_ranks_first():
    hits = rank_results("2.4 security release")
    assert [item.title for item in hits[:3]] == [
        "2.4.1 Security Release Notes",
        "2.4 upgrade guide",
        "Security bulletin archive",
    ]


def test_empty_query_matches_nothing():
    assert rank_results("   ") == []
