"""Drives the real Streamlit page headlessly (streamlit.testing), with the LLM, Adzuna and all
on-disk state faked or redirected: clarify -> plan -> brief, Back, downloads, compare, quota."""

import sys

import pytest
from streamlit.testing.v1 import AppTest

from scout import adzuna, config, employers, graph, nodes, runner
from scout.version import code_version
from tests import test_graph_offline as fake

APP = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    sys._talent_scout_version = code_version()          # stop app.py from re-importing (and un-faking) modules
    monkeypatch.setattr(nodes, "structured", lambda schema: fake.FakeStructured(schema))
    monkeypatch.setattr(nodes, "with_tools", lambda tools: fake.FakeToolModel())
    monkeypatch.setattr(adzuna, "search_page", fake.fake_search_page)
    monkeypatch.setattr(config, "ADZUNA_APP_ID", "x")
    monkeypatch.setattr(runner, "persist_store", lambda s: None)
    monkeypatch.setattr(graph, "CHECKPOINT_DB", tmp_path / "cp.sqlite")
    monkeypatch.setattr(employers, "MEMORY_FILE", tmp_path / "types.json")
    monkeypatch.setattr(adzuna, "USAGE_FILE", tmp_path / "usage.json")
    fake.fake_search_page.per_call = 45
    import streamlit as st
    st.cache_resource.clear()                           # a fresh graph on this test's checkpoint file


def screen(at):
    md = " ".join(str(m.value) for m in at.markdown)
    if "more detail" in md:
        return "clarify"
    if "Review the search plan" in md:
        return "plan"
    if "Talent market brief" in md:
        return "brief"
    if "Compare two briefs" in md:
        return "compare"
    return "welcome" if "Every brief covers" in md else "?"


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    return at.run()


def back(at):
    next(b for b in at.button if b.key and b.key.startswith("back")).click()
    return at.run()


def research(at, role, location):
    at.sidebar.selectbox[0].set_value(role)
    at.sidebar.selectbox[1].set_value(location)
    return click(at, "Research market")


def test_full_flow_back_and_downloads():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception and screen(at) == "welcome"
    research(at, "Engineer", "Texas, USA")
    assert screen(at) == "clarify"
    for ti in at.text_input:
        if ti.label != "User id (optional)" and not ti.value:
            ti.input("Software engineer")
    click(at, "Continue")
    assert screen(at) == "plan"
    back(at)
    assert screen(at) == "clarify"
    assert "Software engineer" in [ti.value for ti in at.text_input]      # earlier answer kept
    click(at, "Continue")
    click(at, "Approve and fetch postings")
    assert not at.exception and screen(at) == "brief"
    md = " ".join(str(m.value) for m in at.markdown)
    assert "Who is hiring" in md and "Postings per week" in md and "Build " in md
    assert {"Download brief (.pdf)", "Download brief (.md)", "Download brief (.json)"} <= {b.label for b in at.get("download_button")}
    back(at)
    assert screen(at) == "plan"


def test_compare_and_session_limit(monkeypatch):
    monkeypatch.setattr(config, "SEARCHES_PER_SESSION", 2)
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.toggle[0].set_value(False)                 # no plan review: straight to the brief
    research(at, "Data Analyst", "Bangalore, India")
    assert screen(at) == "brief"
    research(at, "Data Analyst", "Texas, USA")
    for ti in at.text_input:
        if ti.label != "User id (optional)" and not ti.value:
            ti.input("All of Texas")
    click(at, "Continue")
    assert screen(at) == "brief"
    click(at, "Compare two briefs")
    assert screen(at) == "compare" and not at.exception
    md = " ".join(str(m.value) for m in at.markdown)
    assert "Bangalore" in md and "Texas" in md and "converted to match" in md          # INR vs USD
    research(at, "Data Analyst", "Bangalore, India")       # third search: over the limit of 2
    assert any("used its searches" in e.value for e in at.sidebar.error)
