# Language: 中文
import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from sau_cli import build_parser
from sau_commands import douyin as douyin_cmd
from uploader.douyin_uploader import main as douyin_main
from uploader.douyin_uploader.main import (
    DouYinArticle,
    load_douyin_article_file,
    parse_douyin_article_blocks,
)


class DouyinArticleParsingTests(unittest.TestCase):
    def test_parse_markdown_blocks_resolves_relative_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            md = """
# 一、模型怎么选

第一段正文。

**1. 哈基米系**
日常轻聊够用。

![实测截图](assets/bill.png)

结尾段落。
"""
            blocks = parse_douyin_article_blocks(md, base_dir=root)
            self.assertEqual(
                blocks,
                [
                    {"type": "h", "text": "一、模型怎么选"},
                    {"type": "p", "text": "第一段正文。"},
                    {"type": "b", "text": "1. 哈基米系"},
                    {"type": "p", "text": "日常轻聊够用。"},
                    {"type": "img", "path": str((root / "assets/bill.png").resolve())},
                    {"type": "p", "text": "结尾段落。"},
                ],
            )

    def test_load_json_article_file_resolves_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            json_file = root / "article.json"
            json_file.write_text(
                json.dumps(
                    {
                        "title": "测试标题",
                        "summary": "测试摘要",
                        "tags": ["人机恋", "酒馆"],
                        "bgm": "我和比奇堡的朋友们",
                        "header_image": "out/header.png",
                        "cover_image": "out/cover.png",
                        "blocks": [
                            {"type": "p", "text": "正文"},
                            {"type": "img", "path": "out/fig1.png"},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            loaded = load_douyin_article_file(json_file)
            self.assertEqual(loaded["title"], "测试标题")
            self.assertEqual(loaded["summary"], "测试摘要")
            self.assertEqual(loaded["tags"], ["人机恋", "酒馆"])
            self.assertEqual(loaded["bgm"], "我和比奇堡的朋友们")
            self.assertEqual(loaded["header_image"], str((root / "out/header.png").resolve()))
            self.assertEqual(loaded["cover_image"], str((root / "out/cover.png").resolve()))
            self.assertEqual(loaded["blocks"][1]["path"], str((root / "out/fig1.png").resolve()))


class DouyinArticleValidationTests(unittest.TestCase):
    def _create_dummy_png(self, path: Path) -> Path:
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
        return path

    def test_validation_rejects_overlong_title_summary_and_too_many_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cover = self._create_dummy_png(root / "cover.png")

            article_title = DouYinArticle("一" * 31, str(root / "cookie.json"), content="正文", cover_image=cover)
            with self.assertRaisesRegex(ValueError, "标题不能超过 30"):
                asyncio.run(article_title.validate_upload_args())

            article_summary = DouYinArticle(
                "合法标题", str(root / "cookie.json"), content="正文", summary="摘" * 31, cover_image=cover
            )
            with self.assertRaisesRegex(ValueError, "摘要不能超过 30"):
                asyncio.run(article_summary.validate_upload_args())

            article_tags = DouYinArticle(
                "合法标题",
                str(root / "cookie.json"),
                content="正文",
                cover_image=cover,
                tags=["a", "b", "c", "d", "e", "f"],
            )
            with self.assertRaisesRegex(ValueError, "最多支持 5 个话题"):
                asyncio.run(article_tags.validate_upload_args())

    def test_validation_requires_cover_or_header_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            article_no_cover = DouYinArticle("合法标题", str(root / "cookie.json"), content="正文")
            with self.assertRaisesRegex(ValueError, "必须设置封面图"):
                asyncio.run(article_no_cover.validate_upload_args())

            header = self._create_dummy_png(root / "header.png")
            article_with_header = DouYinArticle(
                "合法标题", str(root / "cookie.json"), content="正文", header_image=header
            )
            article_with_header.validate_base_args = AsyncMock()
            asyncio.run(article_with_header.validate_upload_args())
            self.assertEqual(article_with_header.cover_image, str(header.resolve()))

    def test_prepare_only_skips_cookie_save_and_closes_browser(self):
        article = DouYinArticle(
            "合法标题",
            "/tmp/cookie.json",
            content="测试正文",
            cover_image="/tmp/cover.png",
            prepare_only=True,
        )
        article.validate_upload_args = AsyncMock()
        article.upload_article_content = AsyncMock()

        page = MagicMock()
        page.goto = AsyncMock()
        context = MagicMock()
        context.new_page = AsyncMock(return_value=page)
        context.storage_state = AsyncMock()
        context.close = AsyncMock()
        browser = MagicMock()
        browser.new_context = AsyncMock(return_value=context)
        browser.close = AsyncMock()
        playwright = MagicMock()
        playwright.chromium.launch = AsyncMock(return_value=browser)

        asyncio.run(article.upload(playwright))

        article.upload_article_content.assert_awaited_once_with(page)
        context.storage_state.assert_not_awaited()
        context.close.assert_awaited_once()
        browser.close.assert_awaited_once()


class DouyinArticleCliTests(unittest.TestCase):
    def test_cli_parses_upload_article_arguments_and_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cover = root / "cover.png"
            cover.write_bytes(b"\x89PNG\r\n\x1a\n")
            md_file = root / "post.md"
            md_file.write_text("# 第一节\n\n正文内容\n", encoding="utf-8")

            parser = build_parser()
            args = parser.parse_args(
                [
                    "douyin",
                    "upload-article",
                    "--account",
                    "creator",
                    "--title",
                    "测试攻略标题",
                    "--summary",
                    "测试摘要",
                    "--content-file",
                    str(md_file),
                    "--cover",
                    str(cover),
                    "--tags",
                    "人机恋,酒馆,哈基米",
                    "--bgm",
                    "我和比奇堡的朋友们",
                    "--prepare-only",
                ]
            )
            self.assertEqual(args.platform, "douyin")
            self.assertEqual(args.action, "upload-article")
            self.assertTrue(args.prepare_only)

            with patch.object(douyin_cmd, "upload_article", AsyncMock()) as mock_upload:
                exit_code = asyncio.run(douyin_cmd.run(args))
            self.assertEqual(exit_code, 0)
            mock_upload.assert_awaited_once()
            req = mock_upload.await_args.args[0]
            self.assertEqual(req.title, "测试攻略标题")
            self.assertEqual(req.summary, "测试摘要")
            self.assertEqual(req.tags, ["人机恋", "酒馆", "哈基米"])
            self.assertEqual(req.bgm, "我和比奇堡的朋友们")
            self.assertEqual(len(req.blocks), 2)
            self.assertTrue(req.prepare_only)


if __name__ == "__main__":
    unittest.main()
