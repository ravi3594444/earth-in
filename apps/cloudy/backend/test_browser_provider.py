import os, unittest
from unittest.mock import patch
import httpx
from cloudy.browser import browser_model_config,decision

class TestProvider(unittest.IsolatedAsyncioTestCase):
    async def test_pinned_aiml_model_and_endpoint(self):
        def fake(req):
            import json
            data=json.loads(req.content)
            self.assertEqual(str(req.url),"https://api.aimlapi.com/v1/chat/completions")
            self.assertEqual(req.headers["Authorization"],"Bearer fake-aiml")
            self.assertEqual(data["model"],"deepseek/deepseek-v4.1-flash-1214")
            self.assertEqual(data["max_tokens"],950)
            return httpx.Response(200,json={"choices":[{"message":{"content":'{"action":"select","index":1,"option":"Purnea"}'}}]})
        with patch.dict(os.environ,{"AIML_API_KEY":"fake-aiml","DEEPSEEK_API_KEY":"unused"},clear=True):
            k,is_aiml=browser_model_config()
            async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as client:
                self.assertEqual((await decision(client,k,{},aiml=is_aiml)).option,"Purnea")

    async def test_hosted_page_rejects_non_public_host_and_hides_raw_eval(self):
        from cloudy.browser import HostedPage
        from unittest.mock import AsyncMock, MagicMock
        kernel=MagicMock()
        kernel.browsers.playwright.execute=AsyncMock()
        page=HostedPage(kernel,"fixture-session")
        with self.assertRaises(ValueError):
            await page.goto("http://127.0.0.1/private")
        with self.assertRaises(ValueError):
            await page.select(0,"not-approved")
        kernel.browsers.playwright.execute.assert_not_awaited()
