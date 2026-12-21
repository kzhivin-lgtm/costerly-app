"""Same sheet Membership with a rejected grammar. Offline provider stub."""
import json
from itertools import combinations
from types import SimpleNamespace

import pytest

from agents import anthropic_adapter as adapter
from observability.runtime import MembershipRequestRejected

ERROR = "The compiled grammar is too large, which would cause performance issues."


def exercise(monkeypatch, n, calls, rejection=ERROR, flaw=None):
    views = {f"G{i}":f"alias{i}" for i in range(n)}
    pairs = list(combinations(views, 2))
    image = dict(type="image", source={})
    def stream(client, **kw):
        assert kw["membership_stage"] == "same_sheet"
        content = kw["messages"][0]["content"]
        assert content[0] is image
        schema = kw["output_config"]["format"]["schema"]
        keys = schema["required"]
        calls.append(keys)
        assert list(schema["properties"]) == keys
        assert content[-1]["text"].splitlines()[1:] == [
            " ".join([key, *(views[i] for i in pairs[int(key[1:])-1])]) for key in keys]
        if rejection and (len(keys) > 6 or n == 4):
            raise MembershipRequestRejected(rejection,dict(http_status=400,stage="same_sheet"),schema)
        rows = {k:dict(decision="different",observation=k) for k in reversed(keys)}
        if flaw and keys[0]=="Q007":
            if flaw=="missing":del rows[keys[-1]]
            if flaw=="foreign":rows["Q999"]=rows[keys[0]]
            if flaw=="empty":rows[keys[0]]["observation"]=""
        text = json.dumps(rows)
        return SimpleNamespace(content=[SimpleNamespace(type="text",text=text)],
                               usage=SimpleNamespace(input_tokens=10,output_tokens=3)),dict(request_finished_at="done")
    monkeypatch.setattr(adapter,"create_claude_message_streamed",stream)
    return adapter.run_detection_same_sheet_review(None,model="claude-sonnet-4-6",required_pairs=pairs,
        aliases=views,review_content=[image,{}],image_count=1,image_bytes=9)


@pytest.mark.parametrize("n,total,count", [(5,10,2),(8,28,5),(9,36,6)])
def test_only_failed_pair_review_is_bounded(monkeypatch,n,total,count):
    calls = []
    result = exercise(monkeypatch,n,calls)
    assert result["status"]=="complete"
    assert len(calls)==1+count and max(map(len,calls[1:]))<=6
    assert sorted(sum(calls[1:],[]))==calls[0]
    assert [r["observation"] for r in result["decisions"]]==calls[0]
    assert [(r["group_id_a"], r["group_id_b"]) for r in result["decisions"]]==list(combinations([f"G{i}" for i in range(n)],2))
    assert sum(row["input_tokens"] for row in result["providers"])==10*count


def test_success_uses_original_single_request(monkeypatch):
    calls=[]
    result=exercise(monkeypatch,9,calls,None)
    assert len(calls)==1 and len(result["decisions"])==36 and result["provider"]["input_tokens"]==10


@pytest.mark.parametrize("n,error",[(8,"invalid media"),(4,ERROR)])
def test_unrelated_error_and_already_small_are_not_retried(monkeypatch,n,error):
    calls=[]
    with pytest.raises(MembershipRequestRejected):
        exercise(monkeypatch,n,calls,error)
    assert len(calls)==1


@pytest.mark.parametrize("flaw",["missing","foreign","empty"])
def test_partial_or_foreign_answer_never_becomes_a_decision(monkeypatch,flaw):
    result=exercise(monkeypatch,8,[],flaw=flaw)
    assert result["status"]=="invalid" and not result["decisions"]
