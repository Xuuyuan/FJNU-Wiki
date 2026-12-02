# 搜索维护与回归检查

## 本次修复

Material 9.8.2 的中文查询分词器存在两个边界问题：候选词的右端点使用
`j < query.length`，不会检查包含最后一个字的完整词；继续分词时的
`q < query.length - 1` 会跳过最后一个单字词。构建索引使用 jieba，查询时
使用主题自身的索引词表分词器，因此仅配置 `lang: zh` 无法修复查询截断。

`hooks/search_compat.py` 在构建结束后修正这两个比较运算。它只接受已经
核对过的函数体，遇到不同实现会终止构建。修正后的 worker 使用内容哈希
文件名，所有生成页面引用同一份修正版，避免命中旧 CDN 或浏览器缓存。
原 worker 保留；修正版不引用已经失效的 source map。

上游实现位置：
[query/segment/index.ts](https://github.com/squidfunk/mkdocs-material/blob/9.8.2/src/templates/assets/javascripts/integrations/search/query/segment/index.ts)。

另外，`search/userdict.txt` 保持“转专业”“校园跑”“教务系统”等校园词完整；
少量小节标题加入明确主题，如“英语四级、六级综测加分”“宿舍水费、电费缴纳”，
沿用原锚点。搜索引擎、结果 UI、英文查询和按页分组继续使用主题实现。

## 本地运行

在仓库根目录运行（Python 3.12）：

```sh
python -m pip install -r requirements.txt
python -m mkdocs serve
```

`jieba_dict_user` 是相对仓库根目录的路径。部署工作流的稀疏检出已包含
`hooks/`、`search/` 和 `requirements.txt`。

## 检查

单元检查需要 Node.js 22；浏览器检查使用 Playwright：

```sh
python -m pip install playwright==1.65.2
python -m playwright install chromium
python -m unittest discover -s tests
python -m mkdocs build --strict
python tests/search_browser.py site
```

也可以使用已安装的 Chrome：`python tests/search_browser.py site --channel chrome`。
截图可通过 `--screenshots <目录>` 保存。GitHub Actions 的 `Search regression`
工作流在 PR 上先运行单元检查和严格构建，再使用 Ubuntu 运行器预装的 Chrome
运行浏览器检查。工作流不需要仓库写权限或 GitHub Token。

浏览器检查覆盖 14 组中文、英文和混合查询，分别运行于 1280px 和 390px
视口。每组查询从空结果开始，检查首条结果的页面和前六个链接中的目标小节。
脚本还验证无结果提示、从嵌套页面点击中文搜索结果跳转到小节，以及子路径部署。
390px 使用桌面浏览器模拟手机视口，真实手机输入法需单独验证。

## 升级主题

`requirements.txt` 固定已经验证的主题版本。升级时先检查上游是否已经修复
上述两个边界；如果已修复，删除兼容 hook 及 `mkdocs.yml` 对应配置，保留
查询回归检查与词典。如果仍需兼容修复，核对新 worker 后更新函数签名，
重新运行全部检查。不要取消未知函数的构建失败检查。

后续可以独立改善多关键词排序和自然语言查询。本次继续沿用主题的部分词
匹配规则，较宽泛的问题仍会返回多个相关页面。
