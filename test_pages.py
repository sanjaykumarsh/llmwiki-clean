"""Tests that building pages never loses facts or creates duplicates."""
import os
import unittest
from unittest import mock

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "t" * 64

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import agent
import database
import server
from database import WikiPage


def page(name, content):
    return {"filename": name, "title": name, "content": content}


def answer(summary, *concepts):
    """What Gemini returns when it builds pages."""
    return {
        "summary_page": summary,
        "concept_updates": list(concepts),
        "log_entry": "## built",
        "index_updates": {"sources_addition": "- [[s]] - x", "concepts_addition": []},
    }


class PageTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        database.Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine, autoflush=False)()
        self.addCleanup(engine.dispose)
        self.addCleanup(self.db.close)

    def add(self, name, content):
        self.db.add(WikiPage(project_id=1, filename=name, title=name, content=content))
        self.db.commit()

    def build(self, *answers, source="new.txt", text="new text"):
        """Build pages with these Gemini answers. Returns the prompts sent."""
        with mock.patch.object(agent, "ask_gemini", side_effect=answers) as ask:
            self.result = agent.run_ingest_from_content(source, text, 1, self.db)
        self.assertEqual(ask.call_count, len(answers))
        return [call.args[0] for call in ask.call_args_list]

    def pages(self):
        rows = self.db.query(WikiPage).filter(WikiPage.filename.notin_(["index.md", "log.md"])).all()
        names = [r.filename for r in rows]
        self.assertEqual(len(names), len(set(names)), f"duplicate pages: {names}")
        return {r.filename: r.content.strip() for r in rows}

    def test_gemini_sees_existing_pages_before_updating_them(self):
        self.add("steel.md", "Steel melts at 1500 degrees.")
        prompts = self.build(answer(page("new.md", "n"), page("steel.md", "merged")))
        self.assertIn("Steel melts at 1500 degrees.", prompts[0])
        self.assertEqual(self.pages(), {"new.md": "n", "steel.md": "merged"})

    def test_page_gemini_was_not_shown_is_merged_not_replaced(self):
        self.add("steel.md", "old fact")
        with mock.patch.object(agent, "MAX_PAGES_CHARS", 3):
            prompts = self.build(
                answer(page("new.md", "n"), page("steel.md", "new fact")),
                {"content": "old fact and new fact"},
            )
        self.assertNotIn("old fact", prompts[0])
        self.assertIn("old fact", prompts[1])
        self.assertIn("new fact", prompts[1])
        self.assertEqual(self.pages()["steel.md"], "old fact and new fact")

    def test_pages_named_in_the_document_are_shown_first(self):
        self.add("copper.md", "c" * 60)
        self.add("mild-steel.md", "s" * 60)
        with mock.patch.object(agent, "MAX_PAGES_CHARS", 100):
            prompts = self.build(answer(page("new.md", "n")), text="All about mild steel.")
        self.assertIn("s" * 60, prompts[0])
        self.assertNotIn("c" * 60, prompts[0])

    def test_edit_made_while_gemini_is_working_is_kept(self):
        self.add("steel.md", "old")

        def edit_then_answer(prompt, model):
            if "PAGE_A" in prompt:
                self.assertIn("edited by hand", prompt)
                return {"content": "all of it"}
            other = sessionmaker(bind=self.db.get_bind())()
            other.query(WikiPage).filter_by(filename="steel.md").one().content = "edited by hand"
            other.commit()
            other.close()
            return answer(page("new.md", "n"), page("steel.md", "from gemini"))

        with mock.patch.object(agent, "ask_gemini", side_effect=edit_then_answer):
            agent.run_ingest_from_content("new.txt", "t", 1, self.db)
        self.assertEqual(self.pages()["steel.md"], "all of it")

    def test_building_the_same_document_twice_updates_its_page(self):
        self.build(answer(page("report.md", "first (source: a.txt)")), source="a.txt")
        self.build(answer(page("report.md", "second (source: a.txt)")), source="a.txt")
        self.assertEqual(self.pages(), {"report.md": "second (source: a.txt)"})
        self.assertEqual(self.result["modified_files"][0]["action"], "updated")

    def test_two_documents_with_the_same_summary_name_are_merged(self):
        self.build(answer(page("report.md", "first (source: a.txt)")), source="a.txt")
        self.build(answer(page("report.md", "second (source: b.txt)")), {"content": "both"}, source="b.txt")
        self.assertEqual(self.pages(), {"report.md": "both"})

    def test_same_page_twice_in_one_answer_is_merged(self):
        self.build(answer(page("steel.md", "summary"), page("steel.md", "concept")), {"content": "both"})
        self.assertEqual(self.pages(), {"steel.md": "both"})

    def test_differently_written_names_are_one_page(self):
        self.add("mild-steel.md", "old")
        self.build(answer(page("new.md", "n"), page("Mild Steel", "merged")))
        self.assertEqual(self.pages(), {"new.md": "n", "mild-steel.md": "merged"})

    def test_page_stored_with_capitals_is_still_found(self):
        self.add("Mild Steel.md", "old")
        self.build(answer(page("new.md", "n"), page("mild-steel.md", "merged")))
        self.assertEqual(self.pages(), {"new.md": "n", "Mild Steel.md": "merged"})

    def test_document_pages_cannot_replace_the_index_or_log(self):
        self.build(answer(page("index.md", "summary"), page("log.md", "concept")))
        self.assertEqual(self.pages(), {"index-page.md": "summary", "log-page.md": "concept"})

    def test_failed_merge_changes_nothing(self):
        self.build(answer(page("report.md", "first (source: a.txt)")), source="a.txt")
        with self.assertRaises(ValueError):
            self.build(answer(page("report.md", "second")), {"content": " "}, source="b.txt")
        self.db.rollback()
        self.assertEqual(self.pages(), {"report.md": "first (source: a.txt)"})

    def test_saved_answer_never_replaces_a_page(self):
        self.add("steel.md", "old fact")
        request = server.SaveQueryRequest(filename="steel.md", title="Steel", content="an answer")
        with mock.patch.object(server, "check_project_access", return_value=(True, True, None)):
            saved = server.save_query_page(1, request, self.db, None)
        self.assertEqual(saved["filename"], "steel-2.md")
        self.assertEqual(self.pages(), {"steel.md": "old fact", "steel-2.md": "an answer"})


if __name__ == "__main__":
    unittest.main()
