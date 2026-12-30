# AI 公司网关（Render 免费档部署）

Agent2API 网关部署到 Render 免费档。免费档文件系统不持久，
`bootstrap.py` 在每次启动时用环境变量里的密钥重建三个提供商
（OpenRouter / Gemini / 火山方舟）并同步模型列表。

密钥只放在 Render 环境变量里，仓库里没有任何密钥。
