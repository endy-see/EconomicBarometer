"""Automated tests for Finance Fabric backend, LLM config loading, and APIs."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib import error as urllib_error
from urllib import request as urllib_request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from llm_client import LlmConfig, load_llm_config
from server import create_server
from my_ebooks_service import MyEbooksService
from csindex_service import build_csi_daily_monitor


class TestDailyMarketMonitor(unittest.TestCase):
    def test_volume_and_matched_benchmark(self) -> None:
        rows = [{"date": f"2026-01-{i:02}", "open": 100, "low": 99, "high": 125,
                 "close": 99 + i, "vol": (2 if i == 21 else 1) * 1e8, "val": 999}
                for i in range(1, 22)]
        series = {"000985": rows, "000300": [dict(row, close=100) for row in rows]}
        snapshot = build_csi_daily_monitor({"source": "中证指数官网", "series": series})
        self.assertEqual(snapshot["bars"][-1]["ohlc"], [100, 120, 99, 125])
        self.assertEqual(snapshot["bars"][-1]["volume"], 2)
        self.assertIn("2.00 倍", snapshot["context"])
        self.assertIn("+20.00 个百分点", snapshot["context"])
        self.assertEqual(snapshot["expmaOrder"], [10, 20, 30, 60, 250, 800, 200, 450])
        self.assertEqual(len(snapshot["expma"]["10"]), 21)
        self.assertEqual(len(snapshot["amoMa5"]), 21)
        self.assertEqual(snapshot["quote"]["close"], 120.0)
        self.assertEqual(snapshot["quote"]["amountTrillion"], 0.1)
        series["000300"].pop()
        rows[-1]["vol"] = 0
        missing = build_csi_daily_monitor({"source": "中证指数官网", "series": series})
        self.assertIsNone(missing["bars"][-1]["volume"])
        self.assertNotIn("倍", missing["context"])
        self.assertIn("同日数据不齐", missing["context"])

    def test_offline_estimates_and_invalid_prices_not_plotted(self) -> None:
        self.assertIn("error", build_csi_daily_monitor({"source": "离线历史里程碑缓存"}))
        invalid = {"date": "2026-12-11", "close": 100, "open": 100, "low": 98, "high": 97}
        self.assertIn("error", build_csi_daily_monitor({"source": "中证指数官网", "series": {"000985": [invalid]}}))


class TestEbookNotePositions(unittest.TestCase):
    def test_positions_survive_reload_in_reading_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            service = MyEbooksService(Path(tmp))
            for page, start in [(3, 80), (2, 42), (2, 0)]:
                service.add_note("book", {"text": "重复", "pageNo": page, "start": start, "end": start + 2})
            saved = MyEbooksService(Path(tmp)).get_notes("book")
            self.assertEqual([(n["pageNo"], n["start"], n["end"]) for n in saved], [(2, 0, 2), (2, 42, 44), (3, 80, 82)])


class TestLlmConfig(unittest.TestCase):
    def test_inherits_knowledge_fabric_env_and_respects_local_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            app_dir = base / "MyInvestigation"
            kf_dir = base / "Hackathon-KnowledgeFabric"
            app_dir.mkdir()
            kf_dir.mkdir()

            (kf_dir / ".env").write_text(
                "\n".join([
                    "PORT=4173",
                    "LLM_API_URL=https://example.ai.azure.com/openai/v1/chat/completions",
                    "LLM_API_KEY=test-kf-key",
                    "LLM_AUTH_MODE=api-key",
                    "LLM_MODEL=gpt-test-kf",
                ]),
                encoding="utf-8",
            )
            cfg = load_llm_config(app_dir, env={})
            self.assertTrue(cfg.configured)
            self.assertEqual(cfg.model, "gpt-test-kf")
            self.assertEqual(cfg.auth_mode, "api-key")
            self.assertIn("KnowledgeFabric-.env", cfg.source)

            # Local override takes precedence over Knowledge Fabric
            (app_dir / ".env").write_text("LLM_MODEL=local-override-model\n", encoding="utf-8")
            cfg2 = load_llm_config(app_dir, env={})
            self.assertEqual(cfg2.model, "local-override-model")
            self.assertEqual(cfg2.key, "test-kf-key")


class TestFinanceServer(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.portfolio_path = Path(self.tmp.name) / "portfolio.json"
        mock_cfg = LlmConfig(
            key="mock-key",
            model="mock-model",
            url="https://example.com/v1/chat/completions",
            auth_mode="bearer",
            configured=True,
            source="test",
        )
        self.server = create_server(
            root=ROOT,
            port=0,
            llm_config=mock_cfg,
            portfolio_path=self.portfolio_path,
            llm_analyzer=lambda detail, cfg: {"content": f"已分析：{detail['title']}", "model": cfg.model},
            llm_chatter=lambda detail, q, h, cfg: {"content": f"关于{detail['title']}的回复：{q}", "model": cfg.model},
            allow_network=False,
        )
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def _request(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib_request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        with urllib_request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_health_and_catalog_and_all_domains_details(self) -> None:
        status, health = self._request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(health["configured"])
        self.assertEqual(health["model"], "mock-model")

        status, catalog = self._request("GET", "/api/catalog")
        self.assertEqual(status, 200)
        domain_ids = [d["id"] for d in catalog["domains"]]
        self.assertEqual(domain_ids, ["macro", "micro", "books", "mine"])

        books_domain = catalog["domains"][2]
        self.assertEqual(books_domain["label"], "读书")
        self.assertEqual([c["id"] for c in books_domain["categories"]], ["invest", "business", "history", "other", "my-ebooks"])
        self.assertEqual([c["label"] for c in books_domain["categories"]], ["投资", "商业", "格局和历史", "其他", "我的"])

        # Verify 六个维度分析市场 is row 1, 中证全指 000985 is row 2, 中证全指全收益 H00985 is row 3
        macro_indices = catalog["domains"][0]["categories"][0]["items"]
        self.assertEqual(macro_indices[0]["id"], "six-dimensions-market")
        self.assertEqual(macro_indices[0]["name"], "六个维度分析市场")
        self.assertEqual(macro_indices[1]["id"], "csi-all-share")
        self.assertEqual(macro_indices[1]["code"], "000985.CSI")
        self.assertEqual(macro_indices[1]["name"], "中证全指")
        self.assertEqual(macro_indices[2]["id"], "csi-all-share-tri")
        self.assertEqual(macro_indices[2]["code"], "H00985.CSI")
        self.assertEqual(macro_indices[2]["name"], "中证全指全收益")

        st, six_dim = self._request("GET", "/api/detail?domain=macro&category=indices&id=six-dimensions-market")
        self.assertEqual(st, 200)
        self.assertTrue(six_dim["isSixDimensions"])

        st, tri_detail = self._request("GET", "/api/detail?domain=macro&category=indices&id=csi-all-share-tri")
        self.assertEqual(st, 200)
        self.assertTrue(tri_detail["compoundGrowth"]["dates"])
        self.assertTrue(tri_detail["csi300CompoundGrowth"]["dates"])
        self.assertEqual(tri_detail["csi300CompoundGrowth"]["code"], "000300.SH")
        self.assertEqual(len(tri_detail["csi300CompoundGrowth"]["curves"]), 4)
        self.assertTrue(tri_detail["divLowVolCompoundGrowth"]["dates"])
        self.assertEqual(len(six_dim["conclusion"]["radarAxes"]), 6)
        self.assertEqual(len(six_dim["dimensions"]), 6)
        for dim in six_dim["dimensions"]:
            self.assertTrue(dim["commentary"])
            self.assertTrue(dim["metrics"])

        st, csi_detail = self._request("GET", "/api/detail?domain=macro&category=indices&id=csi-all-share&range=ALL&freq=week")
        self.assertEqual(st, 200)
        self.assertTrue(csi_detail["isWindBoard"])
        self.assertEqual(csi_detail["chart"]["type"], "kline-expma-channel")
        self.assertEqual(len(csi_detail["chart"]["expma"]), 8)
        self.assertIn("windBoard", csi_detail)
        self.assertEqual(len(csi_detail["windBoard"]["earningsForecast"]["years"]), 6)

        st, tri_detail = self._request("GET", "/api/detail?domain=macro&category=indices&id=csi-all-share-tri&range=ALL&freq=week")
        self.assertEqual(st, 200)
        self.assertTrue(tri_detail["isWindBoard"])
        self.assertEqual(tri_detail["code"], "H00985.CSI")
        self.assertEqual(len(tri_detail["chart"]["expma"]), 8)
        self.assertIn("returnComparison", tri_detail)
        self.assertEqual(len(tri_detail["returnComparison"]["rows"]), 3)
        self.assertEqual(len(tri_detail["returnComparison"]["rows"][0]["annualized"]), 10)
        self.assertEqual(len(tri_detail["returnComparison"]["rows"][0]["cumulative"]), 10)

        # Verify POST /api/refresh updates all data sources cleanly
        st, refreshed = self._request("POST", "/api/refresh", {})
        self.assertEqual(st, 200)
        self.assertTrue(refreshed["ok"])
        self.assertIn("asOfDate", refreshed)
        self.assertIn("latestTradingDate", refreshed)

        # Verify every single category's first item resolves cleanly
        for domain in catalog["domains"]:
            for cat in domain["categories"]:
                self.assertTrue(cat["items"], f"Empty items for {domain['id']}/{cat['id']}")
                first = cat["items"][0]
                st, detail = self._request(
                    "GET",
                    f"/api/detail?domain={domain['id']}&category={cat['id']}&id={first['id']}&range=3M",
                )
                self.assertEqual(st, 200)
                self.assertEqual(detail["id"], first["id"])
                self.assertTrue("chart" in detail or detail.get("isSixDimensions") or detail.get("isBookDetail") or detail.get("isMyEbook") or detail.get("isPaperDetail") or detail.get("isMacroStrategy") or detail.get("viewType") == "index-valuation")
                self.assertIn("kpis", detail)

    def test_portfolio_crud_and_ai_endpoints(self) -> None:
        # Add a custom stock holding
        status, res = self._request(
            "POST",
            "/api/portfolio",
            {
                "kind": "stocks",
                "code": "601318.SH",
                "name": "中国平安",
                "sector": "非银金融",
                "shares": 500,
                "cost": 48.5,
                "current": 54.2,
                "dailyChangePct": 1.15,
                "notes": "测试持仓",
            },
        )
        self.assertEqual(status, 200)
        saved_id = res["saved"]["id"]

        # Fetch its detail
        status, detail = self._request("GET", f"/api/detail?domain=mine&category=stocks&id={saved_id}&range=1M")
        self.assertEqual(status, 200)
        self.assertEqual(detail["title"], "中国平安")
        self.assertEqual(detail["chart"]["markLineValue"], 48.5)

        # AI analyze & chat
        status, analysis = self._request(
            "POST",
            "/api/ai/analyze",
            {"domain": "mine", "category": "stocks", "id": saved_id, "range": "1M"},
        )
        self.assertEqual(status, 200)
        self.assertIn("中国平安", analysis["analysis"])

        status, chat = self._request(
            "POST",
            "/api/ai/chat",
            {"domain": "mine", "category": "stocks", "id": saved_id, "range": "1M", "question": "风险是什么？", "history": []},
        )
        self.assertEqual(status, 200)
        self.assertIn("风险是什么？", chat["reply"])

        # Delete holding
        status, deleted = self._request("DELETE", f"/api/portfolio?kind=stocks&id={saved_id}")
        self.assertEqual(status, 200)
        self.assertTrue(deleted["deleted"])

    def test_stock_freq_and_tencent_00700(self) -> None:
        for freq, rng in (("day", "3M"), ("week", "3Y"), ("month", "ALL")):
            status, detail = self._request(
                "GET",
                f"/api/detail?domain=mine&category=stocks&id=stk-00700&range={rng}&freq={freq}",
            )
            self.assertEqual(status, 200)
            self.assertEqual(detail["code"], "00700.HK")
            self.assertEqual(detail["title"], "腾讯控股")
            self.assertEqual(detail["freq"], freq)
            self.assertTrue(detail["supportsFreq"])
            self.assertTrue(detail["supportsLongRange"])
            self.assertEqual(detail["chart"]["unit"], "港元")
            self.assertTrue(detail["chart"]["dates"])
            self.assertEqual(detail["holding"]["shares"], 200)
            self.assertAlmostEqual(detail["holding"]["costPrice"], 397.1, places=2)
            markers = detail["chart"].get("tradeMarkers") or []
            self.assertEqual(len(markers), 2, f"Expected 2 trade markers for {freq}/{rng}, got {markers}")
            self.assertEqual([m["tradeDate"] for m in markers], ["2026-10-08", "2026-11-17"])
            self.assertEqual([m["price"] for m in markers], [417.2, 377.0])

    def test_functional_medicine_tab_and_paper_detail(self) -> None:
        status, catalog = self._request("GET", "/api/catalog")
        self.assertEqual(status, 200)
        mine = next(d for d in catalog["domains"] if d["id"] == "mine")
        cat_ids = [c["id"] for c in mine["categories"]]
        self.assertEqual(cat_ids, ["stocks", "funds", "overview", "functional-medicine"])
        fm_cat = mine["categories"][-1]
        self.assertEqual(fm_cat["label"], "功能医学")
        self.assertEqual([g["label"] for g in fm_cat["subGroups"]], ["孕期", "幼儿", "成人"])
        for g in fm_cat["subGroups"]:
            group_items = [it for it in fm_cat["items"] if it.get("subGroup") == g["id"]]
            self.assertTrue(group_items, f"Expected papers in subGroup {g['id']}")
            st, detail = self._request(
                "GET",
                f"/api/detail?domain=mine&category=functional-medicine&id={group_items[0]['id']}",
            )
            self.assertEqual(st, 200)
            self.assertTrue(detail["isPaperDetail"])
            self.assertIn("papers", detail["paper"]["localXmlPath"])

    def test_macro_strategy_first_item_and_month_replay(self) -> None:
        status, catalog = self._request("GET", "/api/catalog")
        self.assertEqual(status, 200)
        macro = next(d for d in catalog["domains"] if d["id"] == "macro")
        indicators = next(c for c in macro["categories"] if c["id"] == "indicators")
        self.assertEqual(indicators["items"][0]["id"], "macro-strategy")
        self.assertEqual(indicators["items"][0]["name"], "宏观策略")

        st1, d_nov = self._request(
            "GET",
            "/api/detail?domain=macro&category=indicators&id=macro-strategy&year=2026&month=11",
        )
        self.assertEqual(st1, 200)
        self.assertTrue(d_nov["isMacroStrategy"])
        self.assertEqual(d_nov["selector"]["year"], 2026)
        self.assertEqual(d_nov["selector"]["month"], 11)
        self.assertEqual(len(d_nov["macro"]["charts"]), 4)
        self.assertTrue(d_nov["strategy"]["comm_pe"]["dates"])
        self.assertTrue(d_nov["strategy"]["grow_val"]["dates"])
        self.assertTrue(d_nov["strategy"]["size_div"]["dates"])
        style_interp = d_nov["strategy"].get("style_interpretation") or {}
        self.assertIn("grow_val", style_interp)
        self.assertIn("size_div", style_interp)
        self.assertTrue(style_interp["grow_val"]["status"])
        self.assertTrue(style_interp["size_div"]["status"])
        self.assertTrue(style_interp.get("cross"))
        broad_codes = [row["code"] for row in d_nov["strategy"]["broad_snapshot"]]
        self.assertIn("000510.SH", broad_codes)

        st2, d_prev = self._request(
            "GET",
            "/api/detail?domain=macro&category=indicators&id=macro-strategy&year=2025&month=9",
        )
        self.assertEqual(st2, 200)
        self.assertEqual(d_prev["selector"]["year"], 2025)
        self.assertEqual(d_prev["selector"]["month"], 9)
        self.assertNotEqual(d_nov["selector"]["nbs_latest_ym"], d_prev["selector"]["nbs_latest_ym"])
        self.assertLessEqual(d_prev["strategy"]["comm_pe"]["dates"][-1], "2025-09-30")

    def test_index_valuation_percentiles_item_and_payload(self) -> None:
        status, catalog = self._request("GET", "/api/catalog")
        self.assertEqual(status, 200)
        macro = next(d for d in catalog["domains"] if d["id"] == "macro")
        indices_cat = next(c for c in macro["categories"] if c["id"] == "indices")
        ids = [it["id"] for it in indices_cat["items"]]
        tri_idx = ids.index("csi-all-share-tri")
        self.assertEqual(ids[tri_idx + 1], "index-valuation-percentiles")
        self.assertEqual(ids[tri_idx + 2], "market-bottom-check")

        st_mb, mb_detail = self._request(
            "GET",
            "/api/detail?domain=macro&category=indices&id=market-bottom-check",
        )
        self.assertEqual(st_mb, 200)
        self.assertTrue(mb_detail["isMarketBottom"])
        bd = mb_detail["bottomData"]
        self.assertEqual(len(bd["factors"]), 5)
        self.assertTrue(bd["verdict"])
        self.assertTrue(bd["adviceAction"])
        self.assertTrue(bd["capitalChart"]["dates"])
        self.assertEqual(indices_cat["items"][tri_idx + 1]["name"], "各大指数估值分位点")

        st, detail = self._request(
            "GET",
            "/api/detail?domain=macro&category=indices&id=index-valuation-percentiles",
        )
        self.assertEqual(st, 200)
        self.assertEqual(detail["viewType"], "index-valuation")
        iv = detail["indexValuation"]
        self.assertEqual(len(iv["indices"]), 15)
        self.assertEqual(iv["indices"][0]["id"], "csi-a500")
        self.assertEqual(iv["indices"][-1]["id"], "ndx")
        for it in iv["indices"]:
            sa = it["statsAnalysis"]
            self.assertTrue(sa["dates"])
            for mk in ("pe", "pb", "dy", "erp", "ps", "pcf"):
                self.assertIn(mk, sa["metrics"])
                self.assertEqual(len(sa["metrics"][mk]["data"]), len(sa["dates"]))
            interp = it["interpretation"]
            self.assertTrue(interp["lineReading"])
            self.assertTrue(interp["multiCheck"])
            self.assertTrue(interp["crossModule"])
            self.assertTrue(interp["advice"])

    def test_llm_cache_fallback_and_privacy_isolation(self) -> None:
            # 1. Verify cached analysis is returned when LLM is unavailable (simulating no API key / offline machine)
            from llm_client import LlmAnalysisCache, LlmConfig, LlmError

            with tempfile.TemporaryDirectory() as tmp:
                cache_file = Path(tmp) / "llm_cache.json"
                c = LlmAnalysisCache(cache_file)
                c.set("macro", "indices", "csi-all-share", "历史缓存深度解读文本", "gpt-6-astra")
                # Private stock analysis must NOT be persisted to git-tracked cache
                c.set("mine", "stocks", "stk-00700", "私密持仓分析", "gpt-6-astra")
                self.assertIsNone(c.get("mine", "stocks", "stk-00700"))
                self.assertIsNotNone(c.get("macro", "indices", "csi-all-share"))

                def _failing_llm(_detail, _cfg):
                    raise LlmError(503, "LLM offline")

                offline_cfg = LlmConfig(key="", model="", url="", auth_mode="bearer", configured=False, source="none")
                srv = create_server(
                    port=0,
                    llm_config=offline_cfg,
                    portfolio_path=Path(tmp) / "portfolio.json",
                    llm_cache_path=cache_file,
                    llm_analyzer=_failing_llm,
                    allow_network=False,
                )
                t = threading.Thread(target=srv.serve_forever, daemon=True)
                t.start()
                try:
                    base = f"http://127.0.0.1:{srv.server_address[1]}"
                    with urllib_request.urlopen(f"{base}/api/ai/cached?domain=macro&category=indices&id=csi-all-share", timeout=5) as r:
                        cached_resp = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(cached_resp["cached"])
                    self.assertEqual(cached_resp["analysis"], "历史缓存深度解读文本")

                    req = urllib_request.Request(
                        f"{base}/api/ai/analyze",
                        data=json.dumps({"domain": "macro", "category": "indices", "id": "csi-all-share", "range": "1Y"}).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib_request.urlopen(req, timeout=5) as r:
                        fb_resp = json.loads(r.read().decode("utf-8"))
                    self.assertTrue(fb_resp["fromCache"])
                    self.assertEqual(fb_resp["analysis"], "历史缓存深度解读文本")
                finally:
                    srv.shutdown()
                    srv.server_close()

    def test_books_my_ebooks_tab_and_reader_detail(self) -> None:
        status, catalog = self._request("GET", "/api/catalog")
        self.assertEqual(status, 200)
        books_dom = next(d for d in catalog["domains"] if d["id"] == "books")
        cat_ids = [c["id"] for c in books_dom["categories"]]
        self.assertEqual(cat_ids, ["invest", "business", "history", "other", "my-ebooks"])
        my_cat = books_dom["categories"][-1]
        self.assertEqual(my_cat["label"], "我的")
        self.assertTrue(my_cat["items"], "Expected cached ebooks under 读书 -> 我的")

        first_id = my_cat["items"][0]["id"]
        st, detail = self._request(
                "GET",
                f"/api/detail?domain=books&category=my-ebooks&id={first_id}",
        )
        self.assertEqual(st, 200)
        self.assertTrue(detail["isMyEbook"])
        eb = detail["ebook"]
        self.assertTrue(eb["chapters"])
        self.assertTrue(eb["toc"])
        self.assertTrue(eb["intro"])
        self.assertTrue(eb["mindmap"]["children"])

        # Save bookmark, verify persisted in detail, then restore original state
        orig_bm = detail.get("bookmark")
        st_bm, bm_res = self._request(
            "POST",
            "/api/ebooks/bookmark",
            {
                "bookId": first_id,
                "bookmark": {"pageIdx": 12, "chapterIdx": 4, "chapterTitle": "圆圈正义", "mode": "page", "totalPages": 242},
            },
        )
        self.assertEqual(st_bm, 200)
        self.assertEqual(bm_res["bookmark"]["pageIdx"], 12)
        st2, detail2 = self._request("GET", f"/api/detail?domain=books&category=my-ebooks&id={first_id}")
        self.assertEqual(st2, 200)
        self.assertEqual(detail2["bookmark"]["pageIdx"], 12)
        self._request("POST", "/api/ebooks/bookmark", {"bookId": first_id, "bookmark": orig_bm})

        # Add two reading notes in reverse page order, verify sorted by pageNo ascending, then delete both
        st_n1, n1_res = self._request(
            "POST",
            "/api/ebooks/notes",
            {"bookId": first_id, "note": {"chapterIdx": 4, "chapterTitle": "圆圈正义", "pageNo": 15, "text": "后页笔记测试"}},
        )
        self.assertEqual(st_n1, 200)
        st_n2, n2_res = self._request(
            "POST",
            "/api/ebooks/notes",
            {"bookId": first_id, "note": {"chapterIdx": 4, "chapterTitle": "圆圈正义", "pageNo": 13, "text": "前页笔记测试"}},
        )
        self.assertEqual(st_n2, 200)
        ch4_notes = [n for n in n2_res["notes"] if n["chapterIdx"] == 4 and n["text"] in ("前页笔记测试", "后页笔记测试")]
        self.assertEqual([n["pageNo"] for n in ch4_notes], [13, 15])
        for n in ch4_notes:
            st_del, _ = self._request("DELETE", f"/api/ebooks/notes?bookId={first_id}&noteId={n['id']}")
            self.assertEqual(st_del, 200)

    def test_blocks_non_whitelisted_files(self) -> None:
        req = urllib_request.Request(f"{self.base_url}/server.py", method="GET")
        with self.assertRaises(urllib_error.HTTPError) as ctx:
            urllib_request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 404)


class TestFunctionalMedicineWorkflow(unittest.TestCase):
    def test_delete_clears_cache_records_dismissed_and_prepends_latest(self) -> None:
        import functional_medicine_service as fms

        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            svc = fms.FunctionalMedicineService(pdir, allow_network=False)
            svc.ensure_catalog_loaded()
            target_id = "PMC12064790"
            for suffix in (".xml", ".parsed.json", ".zh.json"):
                (pdir / f"{target_id}{suffix}").write_text('{"aiInterpretation": "x"}', encoding="utf-8")

            # Verify untranslated count reported when LLM is not configured
            offline_cfg = LlmConfig(key="", model="", url="", auth_mode="bearer", configured=False, source="none")
            bg = svc.start_background_translations(offline_cfg)
            self.assertFalse(bg["started"])
            self.assertGreaterEqual(bg["remaining"], 2)

            # Simulate network replenish returning both dismissed paper and a brand-new latest paper
            orig_fetch = fms.fetch_europepmc_papers
            try:
                svc.allow_network = True
                fms.fetch_europepmc_papers = lambda gid, s, e, page_size=30, sort="P_PDATE_D desc": [
                    {
                        "pmcid": target_id,
                        "pmid": "1",
                        "doi": "",
                        "title": "Dismissed Paper",
                        "authors": "",
                        "journal": "Nature",
                        "pubDate": "2026-12-01",
                        "pubYear": "2026",
                        "citedByCount": 5,
                        "language": "eng",
                        "isOpenAccess": True,
                        "abstract": "Dismissed",
                        "subGroup": gid,
                        "isNew": False,
                    },
                    {
                        "pmcid": "PMC9999999",
                        "pmid": "2",
                        "doi": "",
                        "title": "Latest Breakthrough Maternal Microbiome",
                        "authors": "",
                        "journal": "Cell",
                        "pubDate": "2026-12-10",
                        "pubYear": "2026",
                        "citedByCount": 1,
                        "language": "eng",
                        "isOpenAccess": True,
                        "abstract": "Latest",
                        "subGroup": gid,
                        "isNew": False,
                    },
                ]
                res = svc.delete_and_replenish_paper(target_id)
                self.assertEqual(res["deleted"], target_id)
                self.assertEqual(res["added"], ["PMC9999999"])
                for suffix in (".xml", ".parsed.json", ".zh.json"):
                    self.assertFalse((pdir / f"{target_id}{suffix}").exists())
                preg_list = svc._catalog["groups"]["pregnancy"]
                self.assertEqual(preg_list[0]["pmcid"], "PMC9999999")
                self.assertTrue(preg_list[0]["isNew"])
                self.assertNotIn(target_id, [p["pmcid"] for p in preg_list])
                self.assertIn(target_id, svc._catalog["dismissedIds"])
            finally:
                fms.fetch_europepmc_papers = orig_fetch

    def test_paper_media_copy_and_consistent_frame_rendering(self) -> None:
        from paper_media_service import (
            PaperMediaService,
            VIDEO_HEIGHT,
            VIDEO_WIDTH,
            _render_intro_outro_frame,
            _render_scene_frame,
            _split_sentences,
        )

        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            svc = PaperMediaService(pdir)
            self.assertIsNone(svc.get_cached_media_copy("PMC12064790"))
            st0 = svc.get_video_status("PMC12064790")
            self.assertFalse(st0["ready"])
            self.assertFalse(st0["running"])

            chunks = _split_sentences("肠道菌群不仅影响消化，还通过短链脂肪酸调节母胎免疫耐受。维生素D与Omega-3协同抗炎。")
            self.assertGreaterEqual(len(chunks), 2)

            scene = {
                "index": 3,
                "chapterTag": "03 · 机制拆解",
                "headline": "肠道菌群如何守护母胎免疫平衡",
                "visualType": "mechanism_flow",
                "keyPoints": ["膳食纤维发酵产生丁酸", "加固肠上皮紧密连接", "调节Treg免疫耐受"],
                "diagramItems": ["膳食多酚与益生元", "短链脂肪酸丁酸", "母胎免疫稳态"],
                "citationNote": "Nature Communications · PMC12064790",
            }
            img = _render_scene_frame(scene, 8, "孕期", "Nature Communications", "PMC12064790", chunks[0], 0.4)
            self.assertEqual(img.size, (VIDEO_WIDTH, VIDEO_HEIGHT))
            intro = _render_intro_outro_frame(True, "孕期肠道微生态科普", "严谨功能医学解读", "孕期", "Nature Communications", "PMC12064790", ["#功能医学"])
            self.assertEqual(intro.size, (VIDEO_WIDTH, VIDEO_HEIGHT))


if __name__ == "__main__":
    unittest.main()
