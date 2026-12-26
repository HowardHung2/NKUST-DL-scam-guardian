"""The website's rule tables must match the code that really runs."""

import inspect
import re

from app import info, url_check


def test_url_rule_table_matches_check_url():
    src = inspect.getsource(url_check.check_url)
    code = {m.group(1): int(m.group(2)) for m in re.finditer(r'add\("(\w+)",.*?,\s*(\d+)\)', src, re.S)}
    table = {r[0]: r[3] for r in info.URL_RULES}
    assert table == code


def test_readable_patterns():
    assert info._readable(r"帳(戶|號).{0,6}(停用|凍結)") == "帳戶／號…停用／凍結"


def test_method_lists_all_official_categories():
    m = info.method()
    assert len(m["tactics"]) == 25
    assert all("D1" in t["sources"] for t in m["tactics"])
