"""Portfolio-fork integration tests. No network or API keys are used."""
import os
import tempfile
import unittest
from unittest.mock import patch, Mock
from pathlib import Path

# Run these tests in a dedicated process, not against a user's live workspace.
_TEMP = tempfile.TemporaryDirectory(prefix="localize-tests-", ignore_cleanup_errors=True)
os.environ["JIANZHOU_DATA_DIR"] = _TEMP.name
os.environ["JIANZHOU_DEMO"] = "1"
os.environ["JIANZHOU_PORTFOLIO_EMPTY"] = "0"
from fastapi.testclient import TestClient
from app.main import app
from app.db import execute, query_one, close_connection, query, jloads, jdumps
from app.api import set_current_user
from app.api.localization import DEFAULT_BRAND, DEMO_SOURCE


class LocalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = TestClient(app)
        cls.client = cls.context.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None, None, None)
        close_connection()

    def setUp(self):
        for table in ("localization_links", "localization_versions", "localization_brands", "localization_evidence"):
            execute(f"DELETE FROM {table}")
        set_current_user("u-zhou")
        for row in query("SELECT id,content_json FROM profile_versions WHERE user_id='u-zhou'"):
            content = jloads(row["content_json"], {})
            content.pop("localization_brand", None)
            content.pop("product_facts", None)
            execute("UPDATE profile_versions SET content_json=? WHERE id=?", (jdumps(content), row["id"]))

    def request_generation(self, **changes):
        payload = {"source": DEMO_SOURCE, "markets": ["id", "th", "my"], "platform": "Instagram图文", "audience": DEFAULT_BRAND["audience"]}
        payload.update(changes)
        return self.client.post("/api/localization/generate", json=payload)

    def generate(self, **changes):
        r = self.request_generation(**changes)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["data"]["versions"]

    def brand_payload(self, **changes):
        body = {k: DEFAULT_BRAND[k] for k in ("name", "product", "positioning", "facts", "voice", "banned_words", "boundaries", "audience")}
        body.update(changes)
        return body

    def test_pages_and_health(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn('localization-app', r.text)
        self.assertEqual(self.client.get("/legacy").status_code, 200)
        self.assertTrue(self.client.get("/healthz").json()["demo_mode"])

    def test_demo_runs_without_credentials(self):
        data = self.client.get("/api/localization/bootstrap").json()["data"]
        self.assertTrue(data["demo_mode"])
        self.assertEqual(data["count"], 0)
        result = self.generate()
        self.assertEqual(len(result), 3)
        self.assertEqual({v["language"] for v in result}, {"id", "th", "ms"})
        self.assertTrue(all(v["result"]["provider"] == "demo_input_template" for v in result))
        self.assertTrue(all(v["status"] == "DRAFT" for v in result))
        saved = self.client.get("/api/localization/versions").json()["data"]
        self.assertEqual(len(saved), 3)

    def test_market_and_language_are_independent(self):
        versions = self.generate(markets=["my"], languages={"my": "en"})
        self.assertEqual(versions[0]["language"], "en")
        self.assertIn("Meet", versions[0]["result"]["content"])

    def test_duplicate_markets_deduplicated(self):
        self.assertEqual(len(self.generate(markets=["id", "id"])), 1)

    def test_invalid_language_leaves_no_partial_batch(self):
        r = self.request_generation(languages={"th": "xx"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.client.get("/api/localization/versions").json()["data"], [])

    def test_invalid_platform_rejected(self):
        self.assertEqual(self.request_generation(platform="not-a-platform").status_code, 422)

    def test_blank_source_rejected(self):
        self.assertEqual(self.request_generation(source="     ").status_code, 400)

    def test_custom_source_not_presented_as_real_translation(self):
        v = self.generate(source="这是用户自定义内容，不是预置产品。", markets=["my"])[0]
        self.assertIn("当前输入", v["result"]["note"])
        self.assertIn("不是", v["result"]["note"])
        self.assertEqual(v["source_text"], "这是用户自定义内容，不是预置产品。")

    def test_brand_save_and_version_snapshot(self):
        before = self.generate(markets=["id"])[0]
        r = self.client.put("/api/localization/brand", json=self.brand_payload(name="新示例品牌"))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["data"]["revision"], 1)
        self.assertEqual(self.client.get("/api/localization/versions").json()["data"][0]["brand"]["name"], before["brand"]["name"])

    def test_empty_brand_facts_rejected(self):
        self.assertEqual(self.client.put("/api/localization/brand", json=self.brand_payload(facts=[" "])).status_code, 400)

    def test_edit_keeps_original_and_monotonic_versions(self):
        v = self.generate(markets=["id"])[0]
        for expected in (2, 3):
            r = self.client.put("/api/localization/versions/" + v["id"], json={"content": "Edited draft.", "status": "DRAFT"})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["data"]["version_no"], expected)
        saved = self.client.get("/api/localization/versions").json()["data"]
        self.assertEqual(len(saved), 3)
        original = next(x for x in saved if x["id"] == v["id"])
        self.assertEqual(original["result"]["content"], v["result"]["content"])

    def test_risky_review_rejected_but_draft_allowed(self):
        v = self.generate(markets=["id"])[0]
        url = "/api/localization/versions/" + v["id"]
        r = self.client.put(url, json={"content": "100% guaranteed 全网第一", "status": "REVIEWED"})
        self.assertEqual(r.status_code, 400)
        r = self.client.put(url, json={"content": "100% guaranteed 全网第一", "status": "DRAFT"})
        self.assertEqual(r.status_code, 200)
        self.assertGreater(r.json()["data"]["result"]["checks"]["risk_count"], 0)

    def test_review_confirmation_is_not_safety_certification(self):
        v = self.generate(markets=["my"])[0]
        r = self.client.put("/api/localization/versions/" + v["id"], json={"content": v["result"]["content"], "status": "REVIEWED"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["data"]["status"], "REVIEWED")
        self.assertIn("人工审核", r.json()["data"]["result"]["checks"]["warnings"][-1]["text"])

    def test_evidence_url_and_date_validation(self):
        body = {"market": "all", "title": "样本观察", "source": "客户资料", "url": "https://example.com/sample", "finding": "一个样本，不能推广到整个市场。", "limitation": "未核实", "date": "2026-12-07"}
        r = self.client.post("/api/localization/evidence", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["data"]["status"], "user_supplied")
        self.assertEqual(self.client.post("/api/localization/evidence", json={**body, "url": "javascript:alert(1)"}).status_code, 400)
        self.assertEqual(self.client.post("/api/localization/evidence", json={**body, "date": "bad-date"}).status_code, 400)

    def test_creator_context_ownership_not_remote_auth(self):
        v = self.generate(markets=["id"])[0]
        set_current_user("another-local-profile")
        self.assertEqual(self.client.get("/api/localization/versions").json()["data"], [])
        self.assertEqual(self.client.put("/api/localization/versions/" + v["id"], json={"content": "test", "status": "DRAFT"}).status_code, 404)


    def test_mode_change_cannot_silently_call_real_model(self):
        with patch("app.api.localization.config.DEMO_MODE", False), patch("app.api.localization.get_llm_provider") as provider:
            r = self.request_generation(expected_mode="demo")
            self.assertEqual(r.status_code, 400)
            provider.assert_not_called()

    def test_real_model_contract_with_mock_no_paid_call(self):
        provider = Mock()
        provider.last_model = "test-model"
        provider._json.return_value = {"content": "A new draft.", "strategy": "基于给定受众的待验证方案", "changes": ["结构重组"], "visual_brief": "简洁产品图", "review": "需要人工审核"}
        with patch("app.api.localization.config.DEMO_MODE", False), patch("app.api.localization.get_llm_provider", return_value=provider):
            r = self.request_generation(markets=["my"], languages={"my": "en"}, expected_mode="real")
        self.assertEqual(r.status_code, 200, r.text)
        item = r.json()["data"]["versions"][0]
        self.assertFalse(item["result"]["demo"])
        self.assertEqual(item["result"]["provider"], "test-model")
        args = provider._json.call_args.args
        self.assertIn("产品事实", args[1])
        self.assertIn("轻行 LUMO", args[2])

    def test_real_output_failure_is_not_replaced_with_demo(self):
        provider = Mock()
        provider._json.return_value = {"content": ""}
        with patch("app.api.localization.config.DEMO_MODE", False), patch("app.api.localization.get_llm_provider", return_value=provider):
            r = self.request_generation(markets=["id"], expected_mode="real")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.client.get("/api/localization/versions").json()["data"], [])

    def test_custom_product_does_not_leak_fixed_cup_content(self):
        brand = self.brand_payload(name="远行 WAY", product="通勤背包", facts=["容量 20L", "独立电脑隔层"])
        self.assertEqual(self.client.put("/api/localization/brand", json=brand).status_code, 200)
        source = "背包拥有20L容量和独立电脑隔层，面向通勤用户。"
        result = self.generate(source=source, markets=["my"])[0]
        self.assertIn("通勤背包", result["result"]["content"])
        self.assertIn(source, result["result"]["content"])
        self.assertNotIn("450", result["result"]["content"])
        self.assertNotIn("LUMO", result["result"]["content"])
        self.assertNotIn("杯", result["result"]["content"])
        bootstrap = self.client.get("/api/localization/bootstrap").json()["data"]
        self.assertIn("20L", bootstrap["source"])
        self.assertNotIn("杯", bootstrap["source"])

    def test_shared_brand_reaches_profile_and_visuals(self):
        self.assertEqual(self.client.put("/api/localization/brand", json=self.brand_payload(name="共享品牌", facts=["测试产品事实"])).status_code, 200)
        profile = self.client.get("/api/profile/active").json()["data"]
        self.assertIn("共享品牌", str(profile))
        self.assertIn("测试产品事实", str(profile))
        visual = self.client.get("/api/visuals/profile").json()["data"]["brand"]
        self.assertEqual(visual["name"], "共享品牌")
        self.assertEqual(visual["product_facts"], ["测试产品事实"])

    def test_generation_connects_original_drafts_and_tasks(self):
        item = self.generate(markets=["id"])[0]
        links = item["links"]
        project = self.client.get("/api/creation/projects/"+links["project_id"]).json()["data"]
        self.assertEqual(project["drafts"][-1]["content"], item["result"]["content"])
        self.assertEqual(project["drafts"][-1]["id"], links["draft_version_id"])
        self.assertEqual(project["context"]["localization"]["language"], "id")
        self.assertTrue(project["linked_tasks"])
        again = self.client.post("/api/localization/versions/"+item["id"]+"/connect").json()["data"]
        self.assertEqual(again, links)

    def test_revision_reuses_project_and_keeps_exact_draft_link(self):
        item = self.generate(markets=["my"])[0]
        revised = self.client.put("/api/localization/versions/"+item["id"],json={"content":"A changed draft.","status":"DRAFT"}).json()["data"]
        self.assertEqual(revised["links"]["project_id"], item["links"]["project_id"])
        self.assertNotEqual(revised["links"]["draft_version_id"], item["links"]["draft_version_id"])
        project = self.client.get("/api/creation/projects/"+item["links"]["project_id"]).json()["data"]
        self.assertEqual(project["drafts"][-1]["content"], "A changed draft.")

    def test_single_shell_no_legacy_jump_or_iframe(self):
        html = self.client.get("/").text
        self.assertNotIn("/legacy#", html)
        self.assertNotIn("<iframe", html)
        self.assertIn("nativeComponent", html)
        self.assertEqual(self.client.get("/legacy").text, html)

    def test_advanced_profile_edit_updates_shared_brand_and_visuals(self):
        self.client.put("/api/localization/brand", json=self.brand_payload())
        row = query_one("SELECT content_json FROM profile_versions WHERE user_id='u-zhou' AND active=1")
        content = jloads(row["content_json"], {})
        content["ip_name"] = "访谈更新后的品牌"
        content["expression_style"] = ["简练直接"]
        r = self.client.post("/api/profile/versions", json={"content": content, "reason": "访谈修改", "source": "人工确认", "activate": True})
        self.assertEqual(r.status_code, 200, r.text)
        brand = self.client.get("/api/localization/bootstrap").json()["data"]["brand"]
        self.assertEqual(brand["name"], "访谈更新后的品牌")
        self.assertEqual(brand["voice"], ["简练直接"])
        visual = self.client.get("/api/visuals/profile").json()["data"]["brand"]
        self.assertEqual(visual["name"], brand["name"])
        self.assertEqual(visual["voice"], "简练直接")

if __name__ == "__main__":
    unittest.main(verbosity=2)
