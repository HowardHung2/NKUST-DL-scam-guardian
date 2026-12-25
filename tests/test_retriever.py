import json

from app.retriever import KNOWLEDGE, corpus_info, search
from app.rules import TACTICS


def test_corpus_is_the_official_165_list():
    info = corpus_info()
    assert info["methods"] == 25 and info["phrases"] == 288
    assert info["url"] == "https://165dashboard.tw/fraud-method"


def test_every_official_category_has_a_rule():
    names = {m["name"] for m in json.loads(KNOWLEDGE.read_text(encoding="utf-8"))["methods"]}
    assert names <= {t.name for t in TACTICS}


def test_fake_prosecutor_matches_official_phrase():
    hits = search("您的身分遭冒用涉及洗錢，偵查不公開，請加LINE製作線上筆錄")
    assert hits and hits[0].method == "假冒機構(公務員)詐騙"


def test_seller_scam_matches_fake_buyer_category():
    hits = search("您的賣場尚未完成實名認證，買家款項已被凍結，請聯絡客服")
    assert hits[0].method == "假買家騙賣家詐騙"


def test_family_message_matches_nothing():
    assert search("媽，我今天晚上七點回家吃飯") == []
