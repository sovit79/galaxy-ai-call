"""bin/aicall 핵심 로직 단위 테스트 (실기기 없이 돌아간다)."""
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AICALL = os.path.join(ROOT, "bin", "aicall")


def load_aicall():
    loader = importlib.machinery.SourceFileLoader("aicall_mod", AICALL)
    spec = importlib.util.spec_from_file_location("aicall_mod", AICALL, loader=loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


mod = load_aicall()


def node(text, rid, y1=0, desc="", clickable=False):
    return mod._mk(text, "com.samsung.android.incallui:id/" + rid,
                   0, y1, 400, y1 + 80, desc=desc, clickable=clickable)


class TranscriptTest(unittest.TestCase):
    def test_first_remote_messages_are_new(self):
        t = mod.Transcript()
        self.assertEqual(t.merge(["여보세요", "누구세요"]), ["여보세요", "누구세요"])

    def test_same_screen_twice_is_not_new(self):
        t = mod.Transcript()
        t.merge(["a"])
        self.assertEqual(t.merge(["a"]), [])

    def test_appended_bubble_is_new(self):
        t = mod.Transcript()
        t.merge(["a", "b"])
        self.assertEqual(t.merge(["a", "b", "c"]), ["c"])

    def test_scrolled_screen_does_not_repeat_old_messages(self):
        t = mod.Transcript()
        t.merge(["a", "b", "c"])
        self.assertEqual(t.merge(["b", "c"]), [])          # 위가 잘려 나가도 반복 없음
        self.assertEqual(t.merge(["b", "c", "d"]), ["d"])

    def test_duplicate_text_counts_as_new_occurrence(self):
        t = mod.Transcript()
        t.merge(["네"])
        self.assertEqual(t.merge(["네", "네"]), ["네"])

    def test_no_overlap_falls_back_to_latest_line(self):
        t = mod.Transcript()
        t.merge(["a", "b"])
        self.assertEqual(t.merge(["x", "y"]), ["y"])
        self.assertEqual(t.merge(["x", "y"]), [])

    def test_empty(self):
        t = mod.Transcript()
        self.assertEqual(t.merge([]), [])
        self.assertEqual(t.merge(["  "]), [])

    def test_remote_list_is_bounded(self):
        t = mod.Transcript()
        t.MAX = 5
        for i in range(20):
            t.merge([f"m{i}"])
        self.assertLessEqual(len(t.remote), 5)


class ScreenParsingTest(unittest.TestCase):
    def test_bubble_list_orders_by_y_and_filters(self):
        nodes = [
            node("둘째", "remote_message", y1=300),
            node("첫째", "remote_message", y1=100),
            node("제 답", "local_message", y1=200),
            node("", "remote_message", y1=400),
            node("보내기", "text_call_submit_button", y1=500),
        ]
        saved = mod.screen
        mod.screen = lambda: nodes
        try:
            items = mod.bubble_list()
        finally:
            mod.screen = saved
        self.assertEqual([b["side"] for b in items], ["them", "me", "them"])
        self.assertEqual(mod.remote_texts(items), ["첫째", "둘째"])

    def test_field_empty_recognizes_placeholder(self):
        self.assertTrue(mod.field_empty(None))
        self.assertTrue(mod.field_empty({"text": ""}))
        self.assertTrue(mod.field_empty({"text": "답변을 입력하세요"}))
        self.assertFalse(mod.field_empty({"text": "안녕하세요"}))

    def test_by_rid_matches_tail(self):
        ns = [node("x", "text_call_message_edit_text")]
        self.assertIsNotNone(mod.by_rid(ns, "text_call_message_edit_text"))
        self.assertIsNone(mod.by_rid(ns, "text_call_submit_button"))

    def test_find_requires_label(self):
        ns = [node("텍스트 통화", "text_call_submit_button", clickable=True)]
        self.assertIsNotNone(mod.find(ns, "텍스트 통화", clickable=True))
        self.assertIsNone(mod.find(ns, "텍스트 통화", clickable=False))


class PromptTest(unittest.TestCase):
    def test_resolve_tone(self):
        self.assertEqual(mod.resolve_tone("casual", ""), "casual")
        self.assertEqual(mod.resolve_tone("polite", "반말로 해"), "polite")
        self.assertEqual(mod.resolve_tone("auto", "친구처럼 편하게"), "casual")
        self.assertEqual(mod.resolve_tone("auto", "정중하게"), "polite")
        self.assertEqual(mod.resolve_tone("auto", "안부를 물어봐"), "polite")

    def test_tone_rule_bans_politeness_for_casual(self):
        r = mod.tone_rule("casual")
        self.assertIn("반말", r)
        self.assertIn("금지", r)

    def test_lang_rule_table(self):
        for code in mod.LANGS:
            self.assertIn(code, mod.LANG_RULE)
        self.assertEqual(mod.LANG_RULE["ko"], "")
        self.assertIn("English", mod.LANG_RULE["en"])

    def test_opener_constant_defined(self):
        # 과거 이 자리에 정의되지 않은 OPENER 변수가 들어가 수신 응대가 매번 죽었다.
        self.assertTrue(mod.INCOMING_OPENER)
        self.assertIn(mod.INCOMING_OPENER, mod.INCOMING_PROMPT)

    def test_trim_history_keeps_system_and_tail(self):
        hist = [{"role": "system", "content": "S"}] + [
            {"role": "user", "content": str(i)} for i in range(40)]
        out = mod.trim_history(hist, keep=6)
        self.assertEqual(out[0]["content"], "S")
        self.assertEqual(len(out), 7)
        self.assertEqual(out[-1]["content"], "39")
        short = hist[:4]
        self.assertEqual(mod.trim_history(short, keep=6), short)


class InboxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="aicall-inbox-")
        self.saved_home = mod.HOME
        self.saved_qwen = mod.qwen
        self.saved_lang = mod.opt_lang[0]
        mod.HOME = self.tmp
        mod.opt_lang[0] = "ko"

    def tearDown(self):
        mod.HOME = self.saved_home
        mod.qwen = self.saved_qwen
        mod.opt_lang[0] = self.saved_lang

    def test_outgoing_inbox_written_with_goal(self):
        mod.qwen = lambda *a, **k: "요약 첫줄\n요약 둘째줄"
        hist = [{"role": "system", "content": "sys"},
                {"role": "user", "content": "상대: 여보세요"},
                {"role": "assistant", "content": "치킨 예약 가능할까요?"}]
        path = mod.write_inbox(hist, "outgoing", goal="치킨 예약")
        self.assertTrue(os.path.exists(path))
        self.assertTrue(os.path.basename(path).endswith("-out.md"))
        txt = open(path, encoding="utf-8").read()
        self.assertIn("목표: 치킨 예약", txt)
        self.assertIn("## 요약", txt)
        self.assertIn("요약 첫줄", txt)
        self.assertIn("## 기록", txt)
        self.assertIn("치킨 예약 가능할까요?", txt)

    def test_incoming_inbox_written(self):
        mod.qwen = lambda *a, **k: "상대: 누구세요"
        path = mod.write_inbox([{"role": "assistant", "content": "네, 말씀하세요."}], "incoming")
        self.assertTrue(os.path.basename(path).endswith("-in.md"))
        self.assertIn("## 요약", open(path, encoding="utf-8").read())

    def test_qwen_failure_still_writes_inbox(self):
        def boom(*a, **k):
            raise RuntimeError("network down")
        mod.qwen = boom
        path = mod.write_inbox([{"role": "user", "content": "x"}], "incoming")
        self.assertIn("(요약 실패: network down)", open(path, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
