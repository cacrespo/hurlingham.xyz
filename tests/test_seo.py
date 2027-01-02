from django.test import TestCase, override_settings


@override_settings(
    ALLOWED_HOSTS=["hurlingham.xyz", "www.hurlingham.xyz", "localhost", "127.0.0.1", "testserver"],
    CANONICAL_ORIGIN="https://hurlingham.xyz",
)
class CanonicalSeoTests(TestCase):
    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_www_redirects_permanently_to_canonical_origin(self):
        resp = self.client.get("/guia/?q=farmacia", HTTP_HOST="www.hurlingham.xyz")
        self.assertEqual(resp.status_code, 301)
        self.assertEqual(resp["Location"], "https://hurlingham.xyz/guia/?q=farmacia")

    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_apex_host_is_not_redirected(self):
        resp = self.client.get("/", HTTP_HOST="hurlingham.xyz")
        self.assertEqual(resp.status_code, 200)

    @override_settings(CANONICAL_HOST_REDIRECT=True)
    def test_localhost_is_not_redirected(self):
        resp = self.client.get("/", HTTP_HOST="localhost:8000")
        self.assertEqual(resp.status_code, 200)

    @override_settings(CANONICAL_HOST_REDIRECT=False)
    def test_redirect_disabled_serves_canonical_origin_tag(self):
        resp = self.client.get("/", HTTP_HOST="www.hurlingham.xyz")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '<link rel="canonical" href="https://hurlingham.xyz/">')
        self.assertContains(resp, '<meta property="og:url" content="https://hurlingham.xyz/">')

    @override_settings(CANONICAL_HOST_REDIRECT=False)
    def test_robots_txt_always_uses_canonical_origin(self):
        resp = self.client.get("/robots.txt", HTTP_HOST="www.hurlingham.xyz")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Sitemap: https://hurlingham.xyz/sitemap.xml")

    @override_settings(CANONICAL_HOST_REDIRECT=False)
    def test_favicon_ico_and_png_links(self):
        resp = self.client.get("/favicon.ico", HTTP_HOST="hurlingham.xyz")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "image/x-icon")
        self.assertGreater(len(b"".join(resp.streaming_content)), 0)

        home = self.client.get("/", HTTP_HOST="hurlingham.xyz")
        self.assertContains(home, 'href="/favicon.ico"')
        self.assertContains(home, 'favicon-48x48.png')
        self.assertContains(home, 'apple-touch-icon.png')
