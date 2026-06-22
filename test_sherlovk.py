import unittest
from unittest.mock import patch, MagicMock
from PIL import Image
import io
import imagehash

import analyzer
import scrapers

class TestSherlovkAnalyzer(unittest.TestCase):
    
    def test_compare_bios_both_empty(self):
        res = analyzer.compare_bios("", "")
        self.assertEqual(res["overall_similarity"], 0.0)
        
    def test_compare_bios_one_empty(self):
        res = analyzer.compare_bios("Active programmer", "")
        self.assertEqual(res["overall_similarity"], 0.0)
        
    def test_compare_bios_identical(self):
        bio = "Hello! I am a software engineer. Python & JS rule! 🐍🚀"
        res = analyzer.compare_bios(bio, bio)
        self.assertGreaterEqual(res["overall_similarity"], 95.0)
        
    def test_compare_bios_different(self):
        bio1 = "Data analyst based in London. Love R and SQL."
        bio2 = "Chef from Paris cooking delicious pastries."
        res = analyzer.compare_bios(bio1, bio2)
        # Should be relatively low similarity
        self.assertLess(res["overall_similarity"], 40.0)

    def test_extract_emojis(self):
        text = "Hello world! 🐍🚀 Developer life ✨"
        emojis = analyzer.extract_emojis(text)
        self.assertIn("🐍", emojis)
        self.assertIn("🚀", emojis)
        self.assertIn("✨", emojis)
        self.assertEqual(len(emojis), 3)

    def test_extract_trackers(self):
        html = """
        <html>
            <head>
                <script>
                    (function(i,s,o,g,r,a,m){i['GoogleAnalyticsObject']=r;i[r]=i[r]||function(){
                    (i[r].q=i[r].q||[]).push(arguments)},i[r].l=1*new Date();a=s.createElement(o),
                    m=s.getElementsByTagName(o)[0];a.async=1;a.src=g;m.parentNode.insertBefore(a,m)
                    })(window,document,'script','https://www.google-analytics.com/analytics.js','ga');
                    ga('create', 'UA-12345678-2', 'auto');
                    ga('send', 'pageview');
                </script>
                <!-- Global site tag (gtag.js) - Google Analytics -->
                <script async src="https://www.googletagmanager.com/gtag/js?id=G-ABC123XYZ"></script>
                <script>
                  window.dataLayer = window.dataLayer || [];
                  function gtag(){dataLayer.push(arguments);}
                  gtag('js', new Date());
                  gtag('config', 'G-ABC123XYZ');
                  gtag('config', 'GTM-XXXXX99');
                </script>
            </head>
            <body>
                <p>Hello world</p>
            </body>
        </html>
        """
        trackers = analyzer.extract_trackers(html)
        self.assertIn("Google Analytics (UA)", trackers)
        self.assertIn("Google Analytics 4 (GA4)", trackers)
        self.assertIn("Google Tag Manager (GTM)", trackers)
        
        self.assertEqual(trackers["Google Analytics (UA)"], ["UA-12345678-2"])
        self.assertEqual(trackers["Google Analytics 4 (GA4)"], ["G-ABC123XYZ"])
        self.assertEqual(trackers["Google Tag Manager (GTM)"], ["GTM-XXXXX99"])

    def test_image_similarity_identical_images(self):
        # Create a mock image in memory
        img = Image.new("RGB", (100, 100), color="red")
        
        # Patch the download_image function to return this image
        with patch("analyzer.download_image") as mock_download:
            mock_download.return_value = img
            
            sim, h1, h2 = analyzer.compute_image_similarity("http://example.com/avatar1.jpg", "http://example.com/avatar2.jpg")
            self.assertEqual(sim, 100.0)
            self.assertEqual(h1, h2)
            
    def test_image_similarity_different_images(self):
        from PIL import ImageDraw
        img1 = Image.new("RGB", (100, 100), color="white")
        draw1 = ImageDraw.Draw(img1)
        draw1.rectangle([10, 10, 50, 50], fill="black")
        
        img2 = Image.new("RGB", (100, 100), color="white")
        draw2 = ImageDraw.Draw(img2)
        draw2.rectangle([50, 50, 90, 90], fill="black")
        
        with patch("analyzer.download_image") as mock_download:
            # First call returns img1, second returns img2
            mock_download.side_effect = [img1, img2]
            
            sim, h1, h2 = analyzer.compute_image_similarity("http://example.com/avatar1.jpg", "http://example.com/avatar2.jpg")
            self.assertLess(sim, 100.0)
            self.assertNotEqual(h1, h2)

class TestSherlovkScrapers(unittest.TestCase):
    
    @patch("requests.get")
    def test_fetch_devto_success(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "username": "testuser",
            "summary": "This is a test devto bio",
            "profile_image": "https://dev.to/avatar.png",
            "website_url": "https://testuser.dev"
        }
        mock_get.return_value = mock_response
        
        res = scrapers.fetch_devto("testuser")
        
        self.assertIsNotNone(res)
        self.assertEqual(res["platform"], "Dev.to")
        self.assertEqual(res["username"], "testuser")
        self.assertEqual(res["bio"], "This is a test devto bio")
        self.assertEqual(res["avatar_url"], "https://dev.to/avatar.png")
        self.assertIn("https://testuser.dev", res["links"])

    @patch("requests.get")
    def test_fetch_devto_not_found(self, mock_get):
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response
        
        res = scrapers.fetch_devto("nonexistentuser")
        self.assertIsNone(res)

if __name__ == "__main__":
    unittest.main()
