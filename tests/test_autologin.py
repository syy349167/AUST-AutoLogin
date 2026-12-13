# -*- coding: utf-8 -*-
"""
离线单元测试：不联网也能跑。
    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import autologin  # noqa: E402


class TestJsonp(unittest.TestCase):
    def test_parse_drcom_jsonp(self):
        text = '     dr1003({"result":0,"msg":1,"msga":"Rad:userid error1"})   '
        data = autologin.parse_jsonp(text)
        self.assertEqual(data["result"], 0)
        self.assertEqual(data["msga"], "Rad:userid error1")

    def test_parse_plain_json(self):
        data = autologin.parse_jsonp('{"result":1,"uid":"x@cmcc"}')
        self.assertEqual(data["result"], 1)

    def test_parse_invalid_raises(self):
        with self.assertRaises(ValueError):
            autologin.parse_jsonp("[1,2,3]")


class TestDecode(unittest.TestCase):
    def test_gbk_page(self):
        raw = "<title>注销页</title>".encode("gbk")
        self.assertIn("注销页", autologin._decode(raw))

    def test_utf8_jsonp(self):
        raw = 'dr1003({"result":1})'.encode("utf-8")
        self.assertIn("dr1003", autologin._decode(raw))


class TestUsername(unittest.TestCase):
    def test_auto_suffix(self):
        cfg = autologin.Config(account="2025000001", password="x", suffix="cmcc")
        self.assertEqual(cfg.username, "2025000001@cmcc")

    def test_already_has_at(self):
        cfg = autologin.Config(account="2025000001@telecom", password="x", suffix="cmcc")
        self.assertEqual(cfg.username, "2025000001@telecom")

    def test_no_suffix(self):
        cfg = autologin.Config(account="2025000001", password="x", suffix="")
        self.assertEqual(cfg.username, "2025000001")

    def test_leading_at_in_suffix(self):
        cfg = autologin.Config(account="2025000001", password="x", suffix="@cmcc")
        self.assertEqual(cfg.username, "2025000001@cmcc")


class TestGetSession(unittest.TestCase):
    def test_online_page(self):
        page = """<!--Dr.COMWebLoginID_1.htm--><title>注销页</title>
                  uid='2025000001@cmcc';v4ip='10.1.167.91';oltime=864000;"""
        with mock.patch.object(autologin, "http_get", return_value=(200, page)):
            info = autologin.get_session("10.255.0.19", 5)
        self.assertTrue(info["online"])
        self.assertEqual(info["uid"], "2025000001@cmcc")
        self.assertEqual(info["ip"], "10.1.167.91")

    def test_login_page_is_offline(self):
        page = "<title>登录页</title><form>...</form>"
        with mock.patch.object(autologin, "http_get", return_value=(200, page)):
            info = autologin.get_session("10.255.0.19", 5)
        self.assertFalse(info["online"])


class TestProbe(unittest.TestCase):
    def setUp(self):
        self.cfg = autologin.Config(account="2025000001", password="pwd", suffix="cmcc")

    def test_online_from_logout_page(self):
        page = "uid='2025000001@cmcc';v4ip='10.1.167.91';"
        with mock.patch.object(autologin, "http_get", return_value=(200, page)):
            online, account = autologin.probe(self.cfg)
        self.assertTrue(online)
        self.assertEqual(account, "2025000001@cmcc")

    def test_online_from_chkstatus(self):
        session_page = "<title>登录页</title>"
        status_body = 'dr1002({"result":1,"uid":"2025000001@cmcc"})'

        def fake_get(url, timeout):
            return (200, status_body) if "chkstatus" in url else (200, session_page)

        with mock.patch.object(autologin, "http_get", side_effect=fake_get):
            online, account = autologin.probe(self.cfg)
        self.assertTrue(online)
        self.assertEqual(account, "2025000001@cmcc")

    def test_offline(self):
        with mock.patch.object(autologin, "http_get", return_value=(200, "<title>登录页</title>")):
            online, account = autologin.probe(self.cfg)
        self.assertFalse(online)
        self.assertEqual(account, "")


class TestLogin(unittest.TestCase):
    def setUp(self):
        self.cfg = autologin.Config(account="2025000001", password="pwd", suffix="cmcc", retries=1)
        self.logger = autologin.setup_logger(None, quiet=True)

    def test_success(self):
        body = 'dr1003({"result":1,"uid":"2025000001@cmcc","ss5":"10.1.167.91"})'
        with mock.patch.object(autologin, "http_get", return_value=(200, body)):
            self.assertTrue(autologin.login(self.cfg, self.logger))

    def test_wrong_password(self):
        body = 'dr1003({"result":0,"msg":1,"msga":"Rad:password error"})'
        with mock.patch.object(autologin, "http_get", return_value=(200, body)):
            self.assertFalse(autologin.login(self.cfg, self.logger))

    def test_bad_request_is_not_success(self):
        body = "<html><body>Error code: 203 Bad request(2)</body></html>"
        with mock.patch.object(autologin, "http_get", return_value=(200, body)):
            self.assertFalse(autologin.login(self.cfg, self.logger))

    def test_http_error_retries_then_fails(self):
        with mock.patch.object(autologin, "http_get", return_value=(500, "boom")):
            with mock.patch.object(autologin.time, "sleep", return_value=None):
                self.assertFalse(autologin.login(self.cfg, self.logger))


class TestBuildUrl(unittest.TestCase):
    def test_url_contains_required_params(self):
        cfg = autologin.Config(account="2025000001", password="p@ss", suffix="cmcc")
        url = autologin.build_login_url(cfg)
        self.assertIn("/drcom/login?", url)
        self.assertIn("callback=dr1003", url)
        self.assertIn("DDDDD=2025000001%40cmcc", url)
        self.assertIn("0MKKey=123456", url)


class TestExplain(unittest.TestCase):
    def test_known_message(self):
        text = autologin.explain("Rad:userid error1", 1)
        self.assertIn("账号不存在", text)

    def test_unknown_message(self):
        text = autologin.explain("something new", 9)
        self.assertIn("something new", text)

    def test_no_message(self):
        text = autologin.explain("", 9)
        self.assertIn("msg=9", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
