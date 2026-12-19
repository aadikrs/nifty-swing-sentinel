from sentinel.alerts import select_new_alerts

R = lambda sym, entry=100.0, stop=95.0, setup="A": {"symbol": sym, "setup": setup, "entry": entry, "stop": stop}


def test_dedup_same_signal():
    send, st = select_new_alerts([R("INFY")], {})
    assert len(send) == 1
    send2, st2 = select_new_alerts([R("INFY")], st)
    assert send2 == []


def test_changed_signal_realerts():
    _, st = select_new_alerts([R("INFY")], {})
    send, _ = select_new_alerts([R("INFY", entry=104.0)], st)
    assert len(send) == 1


def test_gap_then_return_realerts():
    _, st = select_new_alerts([R("INFY")], {})
    _, st = select_new_alerts([], st)           # dropped out
    send, _ = select_new_alerts([R("INFY")], st)
    assert len(send) == 1
