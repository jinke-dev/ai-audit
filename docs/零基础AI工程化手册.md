# 零基础 AI 工程化大白话速查手册

> 由 `auditkit learn handbook` 自动生成 · 面向不懂英语、不懂编程、不懂工程化的普通人。
> 每个术语都附：中文谐音、生活类比、AI 常见原话、反忽悠灵魂反问与一手权威出处（0 编造）。

## 目录

- 第 1 阶段｜先听懂软件和文件（零基础入门）（12 词）
- 第 2 阶段｜听懂 AI 模型怎么干活（12 词）
- 第 3 阶段｜听懂怎么让 AI 自动干活不失控（12 词）
- 第 4 阶段｜听懂怎么验真、防 AI 糊弄（12 词）
- 第 5 阶段｜听懂工程架构与稳定运行（11 词）
- 第 6 阶段｜听懂安全护栏与人类主权（8 词）

---

## 第 1 阶段｜先听懂软件和文件（零基础入门）

### T036 Repository (Repo)（代码仓库）

- **怎么念**：中文谐音“瑞波济托瑞（简称 瑞波）” ｜ 音标 `/rɪˈpɒzɪtəri/` ｜ 难度：入门
- **一句话人话**：一个项目的“专属总文件夹”，连同它从诞生到现在的全部修改历史一起装在里面。
- **生活类比**：就像一套书的专用资料箱，不仅装着最新版书稿，还装着每一天修改过的草稿本。
- **AI 平时会怎么说**：“我先扫一下你这个 Repo 的结构，看有哪些文件。”
- **反忽悠灵魂反问**：你刚才看的是我本地电脑里的文件夹，还是网上的远程仓库？两个版本同步了吗？
- **专业定义（进阶）**：由版本控制系统（如 Git）跟踪管理的项目目录及其完整提交历史数据库。
- **一手出处**：Git Official Documentation, Pro Git Book Ch. 2.1, https://git-scm.com/book/en/v2/Git-Basics-Getting-a-Git-Repository

### T037 Git（版本控制工具）

- **怎么念**：中文谐音“给特” ｜ 音标 `/ɡɪt/` ｜ 难度：入门
- **一句话人话**：专门给项目做“无限次后悔药/时光机”的软件，记下每次谁改了什么，改砸了随时退回。
- **生活类比**：再也不用起名叫“论文_最终版_真最终版_打死不改版.docx”——Git 替你按时间线留好每个版本。
- **AI 平时会怎么说**：“放心改，我们有 Git 跟踪，出问题随时回滚。”
- **反忽悠灵魂反问**：你这次改动前有没有先把我原来的文件存档？没存档的话 Git 可救不回来！
- **专业定义（进阶）**：分布式版本控制系统，用于跟踪文本与文件变更、管理分支与多人合并。
- **一手出处**：Git Official Documentation, About Version Control, https://git-scm.com/book/en/v2/Getting-Started-About-Version-Control

### T038 Commit（提交 / 存档）

- **怎么念**：中文谐音“科米特” ｜ 音标 `/kəˈmɪt/` ｜ 难度：入门
- **一句话人话**：在 Git 里按下一次正式的“保存进度”，顺便写一句这次改了啥的备注。
- **生活类比**：就像打游戏过关时存个档，顺便标上“打赢第三关前的满血装备”。
- **AI 平时会怎么说**：“我已经做了一个 Commit，等会准备 push 上去。”
- **反忽悠灵魂反问**：这个 Commit 里有没有偷偷夹带无关文件、密钥或者我的私人笔记？贴出变更清单看看。
- **专业定义（进阶）**：将暂存区变更写入版本库历史，生成一个带哈希 ID、作者、时间与说明的不可变快照节点。
- **一手出处**：Git Official Documentation, Recording Changes to the Repository, https://git-scm.com/book/en/v2/Git-Basics-Recording-Changes-to-the-Repository

### T039 Branch（分支）

- **怎么念**：中文谐音“布朗奇” ｜ 音标 `/brɑːntʃ/` ｜ 难度：入门
- **一句话人话**：从正式版项目里复印出来的一条“平行试验线”，你在上面随便试错，不弄脏正在用的正式版。
- **生活类比**：就像给菜谱另起一页写“改良版辣椒做法”，试吃满意了再抄回“家传总菜谱”（main 分支）。
- **AI 平时会怎么说**：“我先切个新 Branch 来改，不直接动你的 main 主分支。”
- **反忽悠灵魂反问**：改完是在试验分支上先跑检查再合并吗？千万别直接往正式 main 上硬塞！
- **专业定义（进阶）**：指向某一提交节点的轻量可移动指针，使多条开发线可以并行演进并在完成后合并。
- **一手出处**：Git Official Documentation, Branches in a Nutshell, https://git-scm.com/book/en/v2/Git-Branching-Branches-in-a-Nutshell

### T040 Diff / Patch（差异对比 / 补丁）

- **怎么念**：中文谐音“第夫 / 拍奇” ｜ 音标 `/dɪf/ /pætʃ/` ｜ 难度：入门
- **一句话人话**：把“改之前”和“改之后”逐行比对，红色减号代表删了什么，绿色加号代表添了什么；Patch 就是记录这些增删的小纸条。
- **生活类比**：就像老师用红笔在你的作文稿上划掉错句、在旁边补上新句，一眼看清到底动了哪几个字。
- **AI 平时会怎么说**：“我把改动打成了 Diff/Patch，请你审核一下。”
- **反忽悠灵魂反问**：别光听你嘴上总结，把红绿 Diff 里的关键删减行给我看看——有没有悄悄删掉我原有的功能或测试？
- **专业定义（进阶）**：unified diff 格式文本，用上下文行与 +/- 行精确描述文件集合从基线到目标状态的变更。
- **一手出处**：IEEE Std 1003.1 (POSIX) diff/patch utility specification, https://pubs.opengroup.org/onlinepubs/9699919799/utilities/diff.html

### T041 CLI（命令行工具）

- **怎么念**：中文谐音“C-L-I（三个字母连读）” ｜ 音标 `/ˌsiː el ˈaɪ/` ｜ 难度：入门
- **一句话人话**：不用鼠标点图标，而是靠在“黑框框”里打一行命令让电脑干活的工具。
- **生活类比**：图形界面像去餐厅指着图片点菜；CLI 像直接对后厨喊一声“一碗牛肉面少辣加蛋”，更快也更容易让机器自动复跑。
- **AI 平时会怎么说**：“我给你封装了一个 CLI，你直接在终端敲一行命令就能跑。”
- **反忽悠灵魂反问**：这行命令我复制过去就能直接跑吗？需要什么参数、跑完怎么看成功还是失败？
- **专业定义（进阶）**：Command-Line Interface，通过文本参数输入与标准输出/退出码与用户或其他程序交互的界面。
- **一手出处**：POSIX.1 Utility Conventions (Command-Line Interface), https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap12.html

### T042 JSON（结构化数据格式）

- **怎么念**：中文谐音“杰森” ｜ 音标 `/ˈdʒeɪsən/` ｜ 难度：入门
- **一句话人话**：一种规规矩矩的“带标签表格文字”格式，用花括号 `{}` 和 `"名字": "值"` 写数据，人和程序都能读懂。
- **生活类比**：普通话聊天像写散文；JSON 像填好的快递面单：“收件人: 张三，电话: 138...，到付: 否”，机器一眼就能抓准每一格。
- **AI 平时会怎么说**：“我把结果导成 JSON 了，方便下游工具接着读。”
- **反忽悠灵魂反问**：少个逗号、多了个中文引号，程序就会直接崩溃——你验证过这份 JSON 语法真合法吗？
- **专业定义（进阶）**：JavaScript Object Notation（RFC 8259），轻量级文本数据交换格式，支持对象、数组、字符串、数字、布尔与 null。
- **一手出处**：IETF RFC 8259, The JavaScript Object Notation (JSON) Data Interchange Format, https://datatracker.ietf.org/doc/html/rfc8259

### T043 API（程序接口）

- **怎么念**：中文谐音“A-P-I（三个字母连读）” ｜ 音标 `/ˌeɪ piː ˈaɪ/` ｜ 难度：入门
- **一句话人话**：软件之间互相办事的“对外窗口”——你不用管后厨怎么炒菜，只要照着菜单窗口下单，它就给你端出结果。
- **生活类比**：就像银行柜台的玻璃窗口：你递进去身份证和取款单（参数），柜员按规矩递出来现金（返回值），你不需要自己冲进金库。
- **AI 平时会怎么说**：“我们直接调大模型的 API，或者把功能包成一个 API 给前端用。”
- **反忽悠灵魂反问**：调这个 API 收不收费？超时或报错了怎么处理？我的 API Key 有没有藏好不写在代码里？
- **专业定义（进阶）**：Application Programming Interface，定义两个软件组件之间请求格式、返回结构与错误处理契约的边界。
- **一手出处**：MDN Web Docs, Introduction to web APIs, https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Client-side_APIs/Introduction

### T044 Environment Variable (.env)（环境变量（密钥保险格））

- **怎么念**：中文谐音“因外尔门特 维瑞尔伯（简称 环境变量 / 点env）” ｜ 音标 `/ɪnˈvaɪrənmənt ˈveəriəbl/` ｜ 难度：入门
- **一句话人话**：把密码、API Key、开关参数从代码里搬出来，单独放在系统或 `.env` 小抽屉里，这样把代码发给别人时不会把密码一起送出去。
- **生活类比**：你把食谱分享到网上（开源代码），但不会把自家厨房保险柜密码写在食谱第一行；密码单独锁在家里抽屉（`.env`）。
- **AI 平时会怎么说**：“把你的 API Key 放到 `.env` 文件里，代码里读环境变量就行。”
- **反忽悠灵魂反问**：确认一下 `.env` 已经加进 `.gitignore` 了吗？会不会一不小心被 Commit 上传到 GitHub？
- **专业定义（进阶）**：进程运行时由操作系统或配置加载器注入的键值对，常用于隔离配置与凭据，禁止硬编码进源码。
- **一手出处**：The Twelve-Factor App, III. Config, https://12factor.net/config

### T045 Dependency（外部依赖）

- **怎么念**：中文谐音“迪喷登西” ｜ 音标 `/dɪˈpendənsi/` ｜ 难度：入门
- **一句话人话**：你的项目借用别人已经写好的“现成零件”（比如图表库、PDF 读取包），借来的越多，换电脑越容易缺这少那，也可能带进漏洞。
- **生活类比**：自己用面粉和鸡蛋做面包（零依赖），拿着就能在任何厨房做；如果非要用某品牌的进口预拌粉，缺那包粉整炉面包就做不成。
- **AI 平时会怎么说**：“这个小功能我顺手装个第三方依赖包就能省十行代码。”
- **反忽悠灵魂反问**：Python 自带标准库能不能直接干完？为了十行代码多背一个外部依赖，值不值得？
- **专业定义（进阶）**：项目编译、运行或测试所需的外部软件包/库及其版本约束（如 pyproject.toml、package.json）。
- **一手出处**：NIST SP 800-218 (SSDF v1.1), https://doi.org/10.6028/NIST.SP.800-218

### T046 Open Source & License（开源与许可证）

- **怎么念**：中文谐音“欧喷 索斯 安德 来森斯” ｜ 音标 `/ˌəʊpən ˈsɔːs ænd ˈlaɪsns/` ｜ 难度：入门
- **一句话人话**：开源是“把源代码公开给所有人看”；许可证（LICENSE）就是贴在门口的“使用说明牌”，写明别人能不能免费用、能不能商用、要不要署你的名。
- **生活类比**：公开菜谱还不够，你得写清“欢迎照着做、也欢迎开店卖，只要别说是你自己发明的”（类似 MIT 协议）。
- **AI 平时会怎么说**：“你可以直接开源发到 GitHub，我帮你挂个 MIT LICENSE。”
- **反忽悠灵魂反问**：开源前扫干净里面的私人密钥、客户数据和本地文件路径了吗？私有 git 历史有没有误带出去？
- **专业定义（进阶）**：以可公开获取源码的软件发布方式，并通过具有法律约束力的开源许可证授权复制、修改与再分发条件。
- **一手出处**：Open Source Initiative, The Open Source Definition, https://opensource.org/osd

### T047 Markdown（轻量排版文本）

- **怎么念**：中文谐音“马克当” ｜ 音标 `/ˈmɑːkdaʊn/` ｜ 难度：入门
- **一句话人话**：一种用 `#` 当标题、`-` 当列表、`*` 加粗的“纯文本排版法”，写完在记事本里能看懂，在网页和 AI 眼里也清清楚楚。
- **生活类比**：像写信时随手画个横线、列个 123，既不用打开笨重的 Word 调字体，发给谁都不会乱版。
- **AI 平时会怎么说**：“我把报告和说明都输出成 Markdown（`.md`）文件了。”
- **反忽悠灵魂反问**：里面有没有空标题、没填完的 `TODO` 占位符，或者点不开的本地死链接？
- **专业定义（进阶）**：轻量级标记语言（CommonMark），以易读纯文本语法表示标题、列表、代码块、表格与链接，常用于文档与 README。
- **一手出处**：CommonMark Specification, https://spec.commonmark.org/

## 第 2 阶段｜听懂 AI 模型怎么干活

### T005 Context Engineering（上下文工程）

- **怎么念**：中文谐音“康泰克斯特 恩吉尼尔林” ｜ 音标 `/ˈkɒntekst ˌendʒɪˈnɪərɪŋ/` ｜ 难度：入门
- **一句话人话**：精心挑选“此刻该给模型看什么”。
- **生活类比**：考试开卷时，你不能把整座图书馆搬进考场，而是只把最关键的公式和例题贴在一张 A4 纸上——那张 A4 纸就是上下文工程。
- **AI 平时会怎么说**：“这里得做一下 Context Engineering，不然塞太多无关代码模型会变蠢。”
- **反忽悠灵魂反问**：你现在塞进 AI 脑子里的材料，有没有过期的、重复的、或者根本用不上的废话？
- **专业定义（进阶）**：设计上下文内容、结构、顺序与预算，使模型在有限窗口内获得完成任务所需信息。
- **一手出处**：Anthropic, Effective context engineering for AI agents (2025), https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents

### T017 RAG（检索增强生成）

- **怎么念**：中文谐音“瑞格” ｜ 音标 `/ræɡ/` ｜ 难度：进阶
- **一句话人话**：先去资料里找，再让模型照着回答。
- **生活类比**：闭卷考试 AI 容易凭印象瞎编；RAG 就是先让它在你的资料柜里翻到对应页码，摊在桌上照着答，顺便告诉你出处是第几页。
- **AI 平时会怎么说**：“知识库太大会幻觉，我们接个 RAG 检索增强生成吧。”
- **反忽悠灵魂反问**：如果它第一步“翻资料”就翻错了页，后面回答得再像样也是错的——你怎么测第一步有没有找对？
- **专业定义（进阶）**：先检索外部知识再作为上下文生成回答的方法。
- **一手出处**：Lewis et al. (2020), Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks, NeurIPS, arXiv:2005.11401, https://arxiv.org/abs/2005.11401

### T018 Embedding（向量嵌入）

- **怎么念**：中文谐音“伊姆拜丁” ｜ 音标 `/ɪmˈbedɪŋ/` ｜ 难度：进阶
- **一句话人话**：把文字/图片变成一串数字，便于比较相似度。
- **生活类比**：像把每本书按主题变成一串“坐标数字”放进书架：“苹果手机”和“iPhone”坐标挨得很近，“红富士水果”坐标离得稍远，方便按意思搜索。
- **AI 平时会怎么说**：“我们先用 Embedding 模型把文档切片向量化，存进去搜相似度。”
- **反忽悠灵魂反问**：像订单号、报错码、专有名词这种精确字眼，光靠“意思相近”搜不准，要不要同时保留关键词搜索？
- **专业定义（进阶）**：把对象映射为稠密向量以支持语义检索与聚类。
- **一手出处**：OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans (Embeddings)；Mikolov et al. (2013), Efficient Estimation of Word Representations in Vector Space, arXiv:1301.3781, https://arxiv.org/abs/1301.3781

### T027 Model Routing（模型路由）

- **怎么念**：中文谐音“毛德尔 鲁廷” ｜ 音标 `/ˈmɒdl ˈruːtɪŋ/` ｜ 难度：进阶
- **一句话人话**：什么活交给什么模型干。
- **生活类比**：诊所分诊：量体温填表格让护士来（便宜快），疑难杂症再请主任医师会诊（贵但准），别所有小感冒都挂专家号。
- **AI 平时会怎么说**：“我们可以加个 Model Routing，简单活走小模型，难活走大模型。”
- **反忽悠灵魂反问**：你打算怎么判断“简单”还是“难”？路由分错了导致结果变差，能不能发现？
- **专业定义（进阶）**：根据任务难度、成本与延迟选择不同模型的策略。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (Routing pattern)

### T028 Token & Context Budget（Token 与上下文预算）

- **怎么念**：中文谐音“投肯 安德 康泰克斯特 巴吉特” ｜ 音标 `/ˈtəʊkən ænd ˈkɒntekst ˈbʌdʒɪt/` ｜ 难度：入门
- **一句话人话**：模型按字数计费和限长，所以要精打细算能给它看多少。
- **生活类比**：大模型不按“整篇文章”算，而把文字切成一小块一小块“积木”（Token）来读和计费；上下文预算就是你一次最多买得起、装得下的积木数量。
- **AI 平时会怎么说**：“这个文件太长超了 Token 预算，会被截断或账单爆炸。”
- **反忽悠灵魂反问**：这次操作大概吃掉多少 Token？能不能先用免费本地脚本筛选摘要，再把关键几行喂给模型？
- **专业定义（进阶）**：对单次调用可用的 Token 数量上限及其分配的控制。
- **一手出处**：Anthropic, Effective context engineering for AI agents (2025), https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents (attention budget / context as finite resource)；OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-metrics (gen_ai.client.token.usage)

### T048 LLM（大语言模型）

- **怎么念**：中文谐音“L-L-M（三个字母连读）” ｜ 音标 `/ˌel el ˈem/` ｜ 难度：入门
- **一句话人话**：读过海量书和代码、超级擅长“接下一句话”的智能大脑——它很会写、会聊、会归纳，但不自带查真伪和动手改文件的手。
- **生活类比**：像一个博览群书但有时喜欢“靠语感蒙答案”的超级秘书：让它起草、总结一流，让它独立做财务审计却必须有人复算。
- **AI 平时会怎么说**：“这一步靠 LLM 自己判断就行，不用写确定性规则。”
- **反忽悠灵魂反问**：算账、查格式、验真假这种死规则，为什么要花钱交给会蒙答案的 LLM？不能用写死的代码先算准吗？
- **专业定义（进阶）**：Large Language Model，基于 Transformer 等架构在大规模语料上预训练、按概率预测下一 Token 的生成式模型。
- **一手出处**：NIST AI 600-1 (Generative AI Profile, 2024), https://doi.org/10.6028/NIST.AI.600-1

### T049 Prompt（提示词）

- **怎么念**：中文谐音“普朗普特” ｜ 音标 `/prɒmpt/` ｜ 难度：入门
- **一句话人话**：你发给 AI 的“任务说明书”——目标、规矩、素材和验收要求写得越明白，AI 越少瞎猜。
- **生活类比**：你对新实习生说“帮我搞个方案”，他肯定瞎编；你说“面向小白写 500 字方案、带 3 个例子、不要编数据”，他立刻稳很多。
- **AI 平时会怎么说**：“可能是 Prompt 没写好，我换个说法再试一次。”
- **反忽悠灵魂反问**：问题真在提示词吗？还是你连工具、验收标准和真实数据都没给它，光靠改措辞在碰运气？
- **专业定义（进阶）**：提供给模型的输入指令与上下文文本，包括系统提示（System Prompt）与用户消息（User Prompt）。
- **一手出处**：OpenAI Platform Docs, Prompt engineering guide, https://platform.openai.com/docs/guides/prompt-engineering

### T050 Hallucination（AI 幻觉 / 一本正经瞎编）

- **怎么念**：中文谐音“哈鲁西内申” ｜ 音标 `/həˌluːsɪˈneɪʃn/` ｜ 难度：入门
- **一句话人话**：AI 语气特别自信、排版特别漂亮，但编出了根本不存在的文件、命令、链接、出处或测试结果。
- **生活类比**：就像不认识路却死要面子的路人，言之凿凿给你指了一条压根不存在的“前方右转 50 米地铁站”。
- **AI 平时会怎么说**：“我已经验证通过，引用了最新的行业标准链接……”（但其实根本没跑、链接也是瞎凑的）
- **反忽悠灵魂反问**：出处链接能点开吗？测试真的跑出终端记录了吗？文件真在这个行号吗？拿证据出来！
- **专业定义（进阶）**：生成式模型输出看似合理流畅、但缺乏依据或与事实/输入上下文相违背的内容（NIST 称 confabulation）。
- **一手出处**：NIST AI 600-1 (Generative AI Profile, 2024, Confabulation), https://doi.org/10.6028/NIST.AI.600-1

### T051 Temperature（采样温度（随机度））

- **怎么念**：中文谐音“坦普瑞彻” ｜ 音标 `/ˈtemprətʃər/` ｜ 难度：进阶
- **一句话人话**：控制 AI 是“稳扎稳打老实答题”还是“天马行空自由发挥”的旋钮：调低更稳更一致，调高更有创意但也更爱跑偏。
- **生活类比**：做账和审计要把旋钮拧到接近 0（老实准确）；起小说书名、头脑风暴可以拧高一点多出新花样。
- **AI 平时会怎么说**：“每次输出格式不太一样，我把 Temperature 调到 0 试试。”
- **反忽悠灵魂反问**：即使温度设 0，不同硬件批次也可能轻微波动——关键格式有没有用代码校验兜底？
- **专业定义（进阶）**：解码时用于缩放 logits 概率分布的超参数；越接近 0 输出越确定，越高采样越多样。
- **一手出处**：Google Gemini API Docs, Text generation parameters (temperature), https://ai.google.dev/gemini-api/docs/text-generation

### T052 Structured Output（结构化输出）

- **怎么念**：中文谐音“斯特拉克彻德 奥特普特” ｜ 音标 `/ˈstrʌktʃərd ˈaʊtpʊt/` ｜ 难度：进阶
- **一句话人话**：不让 AI 写一段散文让你自己抠信息，而是逼它按事先画好的“空白表格”（如 JSON 字段）一格一格填好，填错格直接拦下。
- **生活类比**：收简历时发统一报名表（姓名/电话/年限必填），而不是让大家随便发一段散文小作文。
- **AI 平时会怎么说**：“这块接上 Structured Output，下游脚本就能稳稳解析。”
- **反忽悠灵魂反问**：格式对了不代表内容没瞎编——除了校验字段齐全，内容有没有跟原始证据核对？
- **专业定义（进阶）**：通过 JSON Schema 或语法约束解码，使模型返回严格符合预定字段名、类型与枚举值的机器可读数据。
- **一手出处**：OpenAI Platform Docs, Structured Outputs, https://platform.openai.com/docs/guides/structured-outputs

### T053 Prompt Caching（提示词缓存）

- **怎么念**：中文谐音“普朗普特 凯兴” ｜ 音标 `/prɒmpt ˈkæʃɪŋ/` ｜ 难度：进阶
- **一句话人话**：每次都要发同一大段固定规则书时，让平台替你暂存起来，下次重复问只需算新加的那几行，又快又省钱。
- **生活类比**：每次点外卖都把一整页“小区怎么走+放门口别敲门”背给骑手太累；存成“常用备注”，以后只改菜名就行。
- **AI 平时会怎么说**：“把不变的系统规则放最前面，能命中 Prompt Caching 省不少钱。”
- **反忽悠灵魂反问**：你有没有把每轮都在变的当前时间放在最开头？那样会把后面的缓存全搞失效！
- **专业定义（进阶）**：在模型推理侧缓存已处理的固定提示前缀（KV cache），降低后续同前缀请求的延迟与输入 Token 成本。
- **一手出处**：Anthropic Documentation, Prompt caching, https://docs.anthropic.com/en/docs/build-with-claude/prompt-caching

### T054 Chain of Thought (Reasoning)（思维链 / 分步推理）

- **怎么念**：中文谐音“切恩 欧夫 索特（推理链）” ｜ 音标 `/tʃeɪn əv θɔːt/` ｜ 难度：进阶
- **一句话人话**：不让 AI 看到难题直接脱口而出蒙答案，而是让它先把草稿纸上“第一步算什么、第二步核对什么”一步步写出来再下结论。
- **生活类比**：做应用题直接写得数最容易算错；先列算式写过程，自己也能检查中间哪步加错。
- **AI 平时会怎么说**：“这个复杂 bug 要开 Reasoning（推理模型）慢慢想。”
- **反忽悠灵魂反问**：写了一长串漂亮草稿也不代表每步都对——最终答案有没有用真正的代码/测试核验过？
- **专业定义（进阶）**：引导或训练模型在给出最终答案前生成中间推理步骤的范式，可提升多步逻辑、数学与规划任务表现。
- **一手出处**：Wei et al. (2022), Chain-of-Thought Prompting Elicits Reasoning in Large Language Models, arXiv:2201.11903, https://arxiv.org/abs/2201.11903

## 第 3 阶段｜听懂怎么让 AI 自动干活不失控

### T001 Agent（智能体）

- **怎么念**：中文谐音“诶珍特” ｜ 音标 `/ˈeɪdʒənt/` ｜ 难度：进阶
- **一句话人话**：能够自主规划、调用工具并完成任务的 AI 程序。
- **生活类比**：普通聊天 AI 像只动嘴不干活的顾问；Agent 像配了手机、电脑和门禁卡的实习生，能自己查资料、改表格、跑检查，做完再向你汇报。
- **AI 平时会怎么说**：“我可以把这个流程改造成自主 Agent，让它自己规划并调用工具完成。”
- **反忽悠灵魂反问**：这个任务真的需要它自己随机应变吗？还是写死 3 步固定脚本更稳、更省钱？
- **专业定义（进阶）**：在给定目标与约束下，通过循环感知、决策与行动的系统。
- **一手出处**：NIST AI 100-1 (AI RMF 1.0, 2023), https://doi.org/10.6028/NIST.AI.100-1；Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents

### T002 Harness（运行框架/外壳）

- **怎么念**：中文谐音“哈尼斯” ｜ 音标 `/ˈhɑːrnɪs/` ｜ 难度：进阶
- **一句话人话**：包在模型外面、负责让 Agent 真正跑起来的那层程序。
- **生活类比**：模型好比马力很大的发动机，Harness 就是给它装上的车身、方向盘、刹车和仪表盘——没这层壳，发动机再猛也只会原地炸响。
- **AI 平时会怎么说**：“问题不在模型笨，而在你外面的 Harness 没把上下文和终止条件管好。”
- **反忽悠灵魂反问**：你说的 Harness 具体管了哪三件事：给什么工具、出错怎么停、跑完怎么验？
- **专业定义（进阶）**：为 Agent 提供循环驱动、工具分发、上下文组装、权限与终止控制的运行时结构。
- **一手出处**：Anthropic, Effective context engineering for AI agents (2025), https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents；OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans

### T003 Agent Loop（智能体循环）

- **怎么念**：中文谐音“诶珍特 路普” ｜ 音标 `/ˈeɪdʒənt luːp/` ｜ 难度：进阶
- **一句话人话**：Agent 反复“想一步、做一步、看结果”的过程。
- **生活类比**：就像做菜：尝一口咸淡 → 加点盐 → 再尝一口 → 觉得差不多了端上桌。AI 干活也是“看一眼、做一步、查结果、再决定下一步”。
- **AI 平时会怎么说**：“我会在 Agent Loop 里持续观察报错并自我修复，直到通过。”
- **反忽悠灵魂反问**：这个循环最多转几圈就停？如果一直在原地打转，会不会把我的额度烧光？
- **专业定义（进阶）**：感知-决策-行动-观察的循环控制结构。
- **一手出处**：Anthropic, Effective context engineering for AI agents (2025), https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents

### T004 Planner / Executor（规划者与执行者）

- **怎么念**：中文谐音“普兰纳 / 诶克塞克尤特” ｜ 音标 `/ˈplænər/ /ɪɡˈzekjətər/` ｜ 难度：进阶
- **一句话人话**：一个负责拆解计划，一个负责照做。
- **生活类比**：装修时“设计师先画施工图”（Planner），“木工电工照图干活”（Executor），免得工人一边砸墙一边临时瞎想下一步。
- **AI 平时会怎么说**：“我拆成 Planner 负责列计划，Executor 负责按步执行。”
- **反忽悠灵魂反问**：如果计划本身就想错了，Executor 会不会傻乎乎照着错误计划把东西全改坏？谁来审计划？
- **专业定义（进阶）**：将任务规划与具体工具执行分离的架构模式。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (Orchestrator-Workers pattern)

### T006 State Management（状态管理）

- **怎么念**：中文谐音“斯得特 买尼吉门特” ｜ 音标 `/steɪt ˈmænɪdʒmənt/` ｜ 难度：进阶
- **一句话人话**：记住任务做到哪了、中间结果是什么。
- **生活类比**：就像外卖订单上的“已下单→备餐中→骑手已取→已送达”，随时都能查到任务做到哪一步，停电重开也不会重头做。
- **AI 平时会怎么说**：“我们要做好 State Management，把中间状态持久化下来。”
- **反忽悠灵魂反问**：程序突然断网或崩溃，你存下来的状态够不够我知道做到第几步、哪些已经成功了？
- **专业定义（进阶）**：对任务运行状态的保存、更新、读取与恢复机制。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (State and checkpoints)；OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans

### T007 Memory（记忆）

- **怎么念**：中文谐音“迈默瑞” ｜ 音标 `/ˈmeməri/` ｜ 难度：进阶
- **一句话人话**：让系统记住之前的信息。
- **生活类比**：短期记忆像你手里拿的便签条（聊完这场就丢），长期记忆像放在抽屉里的笔记本（下次见面还能翻出来查你的习惯）。
- **AI 平时会怎么说**：“我给系统加上了长期 Memory，能记住你的所有偏好。”
- **反忽悠灵魂反问**：记错了或者过期的记忆怎么删？会不会把隐私和密钥也顺手记进去了？
- **专业定义（进阶）**：跨步骤或跨会话保存并可检索的信息集合，分短期与长期。
- **一手出处**：Anthropic, Effective context engineering for AI agents (2025), https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents (Memory tool)；Anthropic Cookbook, Context engineering: memory, compaction, and tool clearing, https://platform.claude.com/cookbook/tool-use-context-engineering-context-engineering-tools

### T008 Tool Calling（工具调用）

- **怎么念**：中文谐音“图尔 考林” ｜ 音标 `/tuːl ˈkɔːlɪŋ/` ｜ 难度：进阶
- **一句话人话**：让模型按格式请求使用外部函数。
- **生活类比**：大模型本身像被关在玻璃房里的学霸，算不了今天天气也改不了你的表格；Tool Calling 就是递给它一张申请单，外面程序帮它查完再把纸条塞回去。
- **AI 平时会怎么说**：“模型会通过 Tool Calling 自动去调查询接口。”
- **反忽悠灵魂反问**：它能调哪些工具？参数填错了会不会直接把真数据删了或发错邮件？
- **专业定义（进阶）**：模型输出结构化调用请求，由运行框架校验并执行后回传结果。
- **一手出处**：OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-events (execute_tool)；Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents

### T010 Bounded Loop（有界循环）

- **怎么念**：中文谐音“邦迪德 路普” ｜ 音标 `/ˈbaʊndɪd luːp/` ｜ 难度：进阶
- **一句话人话**：给反复执行的过程设上限，避免停不下来。
- **生活类比**：就像微波炉和洗衣机一定要有定时器和跳闸保险——就算卡住了，到点也必须自己停下来，不能通宵空转。
- **AI 平时会怎么说**：“我会一直重试修复，直到所有报错消失。”
- **反忽悠灵魂反问**：最多试几次？最多跑几分钟？超过预算后是停下来问我，还是继续瞎改？
- **专业定义（进阶）**：为循环设定最大步数、时间、费用或失败次数等终止条件。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (stopping conditions and max iterations)；OWASP Top 10 for LLM Applications 2025, https://genai.owasp.org/llm-top-10/ LLM06:2025 Excessive Agency

### T015 Multi-Agent（多智能体）

- **怎么念**：中文谐音“马蒂 诶珍特” ｜ 音标 `/ˌmʌlti ˈeɪdʒənt/` ｜ 难度：深入
- **一句话人话**：用多个各有分工的 Agent 一起干活。
- **生活类比**：就像把一个人能干完的小摊位，改成“前台+采购+厨师+审核”四个人配合：大饭店必须分工，但煎个鸡蛋也配四个人反而沟通扯皮。
- **AI 平时会怎么说**：“我打算搭一个 5 个 Agent 协作的 Multi-Agent 系统来解决。”
- **反忽悠灵魂反问**：一个 AI 干不好吗？拆成多个之后，谁出问题怎么查？多花几倍的 Token 换来什么好处？
- **专业定义（进阶）**：由多个 Agent 分别承担子任务并通过消息或共享状态协作的系统。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (Orchestrator-Workers)

### T016 Handoff（任务交接）

- **怎么念**：中文谐音“罕德奥夫” ｜ 音标 `/ˈhændɒf/` ｜ 难度：深入
- **一句话人话**：一个 Agent 把任务交给另一个 Agent。
- **生活类比**：就像医院分诊台把你转给心内科：交接单必须写清症状和化验结果，不能让你到了诊室从头再讲一遍。
- **AI 平时会怎么说**：“A 完成初稿后通过 Handoff 把上下文交接给 B 去审核。”
- **反忽悠灵魂反问**：交接过去的东西是完整压缩好的交接单，还是丢掉一半关键条件让下一个 AI 瞎猜？
- **专业定义（进阶）**：在 Agent 之间传递上下文、状态与责任的过程或协议。
- **一手出处**：OpenAI Agents SDK, Orchestration and handoffs, https://developers.openai.com/api/docs/guides/agents/orchestration；OpenAI Agents SDK Python, Handoffs, https://openai.github.io/openai-agents-python/handoffs

### T055 MCP (Model Context Protocol)（模型上下文协议（通用插头））

- **怎么念**：中文谐音“M-C-P（三个字母连读）” ｜ 音标 `/ˌem siː ˈpiː/` ｜ 难度：进阶
- **一句话人话**：给 AI 和各种外部工具定好的“通用 Type-C 充电口”——工具做一次 MCP 接口，不管你换哪个 AI 客户端都能插上即用。
- **生活类比**：以前每台手机配一根专用充电线（每个 AI 要单独对接一遍工具）；有了 MCP 就像全世界统一 Type-C 口。
- **AI 平时会怎么说**：“你可以把这个本地检查器做成 MCP Server，接进各个 AI 编辑器里。”
- **反忽悠灵魂反问**：这个 MCP 服务是本地运行的还是联网上传我的代码？哪些工具是只读的、哪些会改文件或发请求？
- **专业定义（进阶）**：开放标准协议，规范 AI 宿主客户端与外部工具/数据源服务（如 stdio/HTTP JSON-RPC）之间的能力发现与调用格式。
- **一手出处**：Model Context Protocol Official Specification, https://modelcontextprotocol.io/specification

### T056 Agent Skill（智能体技能包（操作说明书））

- **怎么念**：中文谐音“诶珍特 斯给尔” ｜ 音标 `/ˈeɪdʒənt skɪl/` ｜ 难度：进阶
- **一句话人话**：装成一份精简“岗位 SOP 说明书”的文件夹：平时只看封面知道什么时候该拿出来用，真干这活时才翻开细读，不白占 AI 脑子。
- **生活类比**：就像厨房墙上的菜谱文件夹：炒蛋时不需要把《满汉全席》三百页全背在脑子里，用到哪道菜再翻哪一页。
- **AI 平时会怎么说**：“我把这个流程做成了 Skill，平时零负担，需要时自动加载。”
- **反忽悠灵魂反问**：主文件是不是写得又臭又长白耗额度？里面引用的脚本和命令是真的安全可信的吗？
- **专业定义（进阶）**：可复用的任务指令、参考资料与可选脚本组合包，采用渐进式披露（先加载元信息，触发后再按需读正文与参考）。
- **一手出处**：Anthropic, Equipping agents for the real world with Agent Skills, https://www.anthropic.com/engineering/equipping-agents-for-the-real-world-with-agent-skills

## 第 4 阶段｜听懂怎么验真、防 AI 糊弄

### T019 Eval（模型输出评测）

- **怎么念**：中文谐音“伊瓦尔” ｜ 音标 `/ɪˈvæl/` ｜ 难度：进阶
- **一句话人话**：系统地检查 AI 的输出好不好、稳不稳。
- **生活类比**：改了配方不能自己尝一口说“嗯挺香”，要拿同一套 20 个老顾客、同一张打分表盲测，看新版到底比旧版好还是差。
- **AI 平时会怎么说**：“我改了下提示词，感觉输出效果好多了！”
- **反忽悠灵魂反问**：你用哪组固定样本测的？改之前几分、改之后几分？有没有把以前跑得好的案例改坏了？
- **专业定义（进阶）**：用固定样本集与评分标准衡量模型或 Agent 输出质量与回归表现的机制。
- **一手出处**：OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-events (gen_ai.evaluation.result)；Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents

### T020 Regression Testing（回归测试）

- **怎么念**：中文谐音“瑞格瑞申 泰斯廷” ｜ 音标 `/rɪˈɡreʃn ˈtestɪŋ/` ｜ 难度：入门
- **一句话人话**：改了新东西后，确认旧功能没被改坏。
- **生活类比**：修水龙头把漏水修好了，但顺手把热水管拧反了——回归测试就是修完后把冷热水全开一遍，确认老功能没跟着坏。
- **AI 平时会怎么说**：“新功能写好了，我已经跑完回归测试，旧功能没受影响。”
- **反忽悠灵魂反问**：你跑的是修之前的旧测试，还是顺手把旧测试改松/删掉了？对比结果贴出来我看看。
- **专业定义（进阶）**：在变更后重新执行相关测试以发现退化。
- **一手出处**：ISTQB Standard Glossary of Terms used in Software Testing v3.1, https://www.istqb.org/downloads/send/20-istqb-glossary/106-extract-of-terms-used-in-the-foundation-level-syllabus.html (Regression testing)

### T031 Evidence Tier（证据分级）

- **怎么念**：中文谐音“艾维登斯 踢尔” ｜ 音标 `/ˈevɪdəns tɪə(r)/` ｜ 难度：进阶
- **一句话人话**：按证据有多硬给结论分级：文档说的最弱，真实运行与持续生产数据最强。
- **生活类比**：法庭断案讲证据分量：口头自夸（文档说“我写好了”）最弱；看到源码（证据）强一点；亲眼跑通测试和验真报告最硬；长期线上效果最铁。
- **AI 平时会怎么说**：“README 里写了支持这个功能，所以我判定它已做好。”
- **反忽悠灵魂反问**：你这是只看了文档声称（E0），还是看了代码（E1）、亲手跑了测试（E2/E3）？没跑过的标“未验证”！
- **专业定义（进阶）**：E0 文档声明、E1 代码/配置、E2 可重复测试或静态检查、E3 真实运行/产物验收、E4 持续生产指标；高等级证据才可支撑高等级评分。
- **一手出处**：Oxford Centre for Evidence-Based Medicine, Levels of Evidence (2009), https://www.cebm.ox.ac.uk/resources/levels-of-evidence/oxford-centre-for-evidence-based-medicine-levels-of-evidence-march-2009；ISTQB Standard Glossary of Terms used in Software Testing v3.1, https://www.istqb.org/downloads/send/20-istqb-glossary/106-extract-of-terms-used-in-the-foundation-level-syllabus.html (validation / objective evidence)；NIST AI 100-1 (AI RMF 1.0, 2023), https://doi.org/10.6028/NIST.AI.100-1

### T057 Unit Test（单元测试）

- **怎么念**：中文谐音“尤尼特 泰斯特（简称 单测）” ｜ 音标 `/ˈjuːnɪt test/` ｜ 难度：入门
- **一句话人话**：给程序里的每一个“小零件”单独写的小考题：每次改完代码一秒钟自动考一遍，确保算账、校验这些基本功没算错。
- **生活类比**：造汽车前，先把螺丝、刹车片、大灯分别放到测试台上压一压、通通电，而不是等整车上高速才发现刹车是坏的。
- **AI 平时会怎么说**：“我补了几条 Unit Test，现在单测全绿。”
- **反忽悠灵魂反问**：这几条单测真在测业务核心和出错情况吗？还是只写了个 `assert True` 走个过场？
- **专业定义（进阶）**：针对最小可测单元（函数、方法、类）的自动化隔离验证，快速发现逻辑回归。
- **一手出处**：ISTQB Standard Glossary of Terms used in Software Testing, https://glossary.istqb.org/

### T058 Assertion（断言（验货条款））

- **怎么念**：中文谐音“阿瑟申” ｜ 音标 `/əˈsɜːʃn/` ｜ 难度：入门
- **一句话人话**：测试里那句硬邦邦的“结果必须等于 X，否则立刻拉警报报错”的检查条款。
- **生活类比**：收快递时合同写明“必须足秤 5 斤且没破损，少一两就拒收”——这句话就是断言。
- **AI 平时会怎么说**：“测试报错了，我顺手把里面的 Assertion 调整了一下就过了。”
- **反忽悠灵魂反问**：等等！你是修好了代码去满足原来的验货条款，还是悄悄把验货条款改成 `assert True` 混过去？
- **专业定义（进阶）**：程序或测试中的布尔判定语句，用于验证实际输出是否符合预期；不满足时抛出异常使测试失败。
- **一手出处**：ISTQB Standard Glossary of Terms used in Software Testing, https://glossary.istqb.org/

### T059 TDD (Test-Driven Development)（测试驱动开发（先出题再答题））

- **怎么念**：中文谐音“T-D-D（三个字母连读）” ｜ 音标 `/ˌtiː diː ˈdiː/` ｜ 难度：进阶
- **一句话人话**：先写一条在旧代码上“保证会报错变红”的考题，再去改代码让它变绿——这样就能铁证这条新测试真的有用、不是摆设。
- **生活类比**：先给病人验血测出指标确实超标（红灯），吃药后再测指标恢复正常（绿灯），才能证明药真管用。
- **AI 平时会怎么说**：“我已经加上新测试并跑通了！”
- **反忽悠灵魂反问**：把你新写的测试放到没改前的旧代码上跑一遍，它会报错变红吗？如果旧代码上就是绿的，说明这测试根本没测到本次改动！
- **专业定义（进阶）**：按“红灯（写失败测试）→ 绿灯（写最小实现使其通过）→ 重构（保持全绿整理代码）”循环推进的开发实践。
- **一手出处**：Martin Fowler, Test Driven Development, https://martinfowler.com/bliki/TestDrivenDevelopment.html

### T060 Mock / Stub（模拟替身 / 假数据桩）

- **怎么念**：中文谐音“莫克 / 斯塔布” ｜ 音标 `/mɒk/ /stʌb/` ｜ 难度：进阶
- **一句话人话**：测试时不想真花钱调 API 或真发微信，就先摆一个“假替身”按剧本吐回固定数据，让你免费、安全、反复练手。
- **生活类比**：演员排练吻戏或爆炸戏时先用替身和道具；但正式上映前，真实机器至少也得抽检验证一次。
- **AI 平时会怎么说**：“没关系，我把接口全 Mock 掉了，测试秒过！”
- **反忽悠灵魂反问**：核心业务流程有没有全被你 Mock 成写死假结果了？你测的到底是真实逻辑，还是在测你自己编的假剧本？
- **专业定义（进阶）**：在测试中替代真实外部依赖（网络、数据库、付费接口）的替身对象，用于隔离逻辑与控制返回值。
- **一手出处**：Martin Fowler, Mocks Aren't Stubs, https://martinfowler.com/articles/mocksArentStubs.html

### T061 Sandbox（沙盒（隔离试验间））

- **怎么念**：中文谐音“三得巴克斯” ｜ 音标 `/ˈsændbɒks/` ｜ 难度：入门
- **一句话人话**：把你的项目原封不动复印一份丢进临时“玻璃隔离间”，让 AI 的改动和命令在里面折腾、跑完直接销毁，真项目一根头发都不碰。
- **生活类比**：研发新烟花先在空旷防爆箱里试炸，确认安全再拿出来，绝不在自家客厅里直接点。
- **AI 平时会怎么说**：“我们会在临时 Sandbox 副本里跑前后对比测试，不会碰你原目录。”
- **反忽悠灵魂反问**：跑完后真的校验过我原目录的哈希没变吗？临时沙盒目录会自动清理干净吗？
- **专业定义（进阶）**：隔离的执行环境或临时副本，限制对宿主文件系统、正式数据与外部网络的副作用。
- **一手出处**：OWASP Sandboxing Cheat Sheet / NIST SP 800-190, https://doi.org/10.6028/NIST.SP.800-190

### T062 CI / CD（自动质检与发布流水线）

- **怎么念**：中文谐音“C-I / C-D（字母连读）” ｜ 音标 `/ˌsiː ˈaɪ / ˌsiː ˈdiː/` ｜ 难度：入门
- **一句话人话**：每次你往仓库提交代码，云端自动雇一个“铁面质检员”把测试、格式、安全全跑一遍，亮红灯就不许合并进正式版。
- **生活类比**：就像工厂流水线尽头的全自动安检门：人会累会偷懒忘跑测试，但安检门每次都会铁面无私把漏网次品挡下来。
- **AI 平时会怎么说**：“推上去等 CI 绿了就能合并了。”
- **反忽悠灵魂反问**：这次改动有没有顺手去改 CI 配置文件（比如把某个检查关掉）？真在多系统上全跑过了吗？
- **专业定义（进阶）**：Continuous Integration / Continuous Delivery，在版本推送或 PR 时自动构建、测试与按策略发布。
- **一手出处**：Martin Fowler, Continuous Integration, https://martinfowler.com/articles/continuousIntegration.html

### T063 Pull Request (PR)（合并请求）

- **怎么念**：中文谐音“普尔 瑞快斯特（简称 P-R）” ｜ 音标 `/pʊl rɪˈkwest/` ｜ 难度：入门
- **一句话人话**：你在试验分支改完代码后，向正式版提交的一张“申请合并审查单”，让机器质检和审核人看完没问题再放进来。
- **生活类比**：就像把新稿件交到编辑部过审：只有总编签字+校对全过（CI 全绿），文章才会真正印进正式杂志。
- **AI 平时会怎么说**：“改好了，我提了个 PR，你看一下。”
- **反忽悠灵魂反问**：PR 里写清改了啥、怎么验的、会不会影响旧功能了吗？是不是全绿而且没有绕过分支保护直接硬推 main？
- **专业定义（进阶）**：在协作平台发起的分支合并申请，汇集变更 Diff、讨论评审、CI 检查状态与合并门禁。
- **一手出处**：GitHub Docs, About pull requests, https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/about-pull-requests

### T064 Linter / Static Analysis（静态检查 / 代码体检器）

- **怎么念**：中文谐音“林特 / 斯泰提克 阿奈乐西斯” ｜ 音标 `/ˈlɪntər / ˈstætɪk əˈnæləsɪs/` ｜ 难度：进阶
- **一句话人话**：不用真的把程序跑起来，光扫一遍源码就能揪出拼写错、未用变量、危险写法、硬编码密钥的“语法体检仪”。
- **生活类比**：就像 Word 里的红色波浪线：还没把文章发出去，它就先把错别字和病句划出来了。
- **AI 平时会怎么说**：“Linter 一直报错，我加了句 `# ruff: noqa` 或 `@ts-nocheck` 就清净了。”
- **反忽悠灵魂反问**：等等！你把整份文件的检查都关了（全局屏蔽），这跟把火警烟感器拿胶带封死有啥区别？请把问题本身修好！
- **专业定义（进阶）**：在不执行代码的前提下解析源码或 AST/正则规则，检测潜在缺陷、安全风险与风格违规的自动化工具。
- **一手出处**：NIST SARD / Static Analysis Tool Exposition (SATE), https://samate.nist.gov/

### T065 Acceptance Criteria（验收标准（收货清单））

- **怎么念**：中文谐音“阿克赛普坦斯 夸伊踢瑞阿” ｜ 音标 `/əkˈseptəns kraɪˈtɪəriə/` ｜ 难度：入门
- **一句话人话**：动手干活之前，由你（项目主人）先白纸黑字写下的“做到哪几条我才肯收货”——写死后不能看结果不好再悄悄降低标准。
- **生活类比**：找装修队前先签好合同：“墙面平、开关通电、垃圾清走、不漏水”，而不是等装完看歪了才改口说“歪一点也挺复古”。
- **AI 平时会怎么说**：“我觉得这个报告写得挺专业、结构也很清晰，算达标了。”
- **反忽悠灵魂反问**：别用“挺专业”这种空话！按我开工前定下的收货清单逐条对，缺哪条就是不通过！
- **专业定义（进阶）**：预先定义且可核验的交付判定条件，需在评测前冻结以防止事后篡改标准迎合输出。
- **一手出处**：ISTQB Standard Glossary of Terms used in Software Testing (Acceptance criteria), https://glossary.istqb.org/

## 第 5 阶段｜听懂工程架构与稳定运行

### T011 Checkpoint（检查点）

- **怎么念**：中文谐音“切克坡因特” ｜ 音标 `/ˈtʃekpɔɪnt/` ｜ 难度：进阶
- **一句话人话**：在任务运行过程中保存一个可以恢复的位置。
- **生活类比**：就像打 boss 前的自动存档点：打输了不用从第一关重打，读档就回到门口。
- **AI 平时会怎么说**：“批处理跑 1000 条太慢了，我加上 Checkpoint 防止中途断掉。”
- **反忽悠灵魂反问**：存档里真的存了足够恢复的数据吗？如果第 501 条挂了，重新跑会重复处理前 500 条吗？
- **专业定义（进阶）**：将任务阶段状态持久化为可恢复快照的机制。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (State and checkpoints)

### T012 Resume（断点续跑）

- **怎么念**：中文谐音“瑞兹尤姆” ｜ 音标 `/rɪˈzjuːm/` ｜ 难度：进阶
- **一句话人话**：从上次中断的地方接着做。
- **生活类比**：看剧看到第 23 分钟关掉网页，明天打开点“继续观看”，直接从第 23 分钟接着播。
- **AI 平时会怎么说**：“已支持 Resume 断点续跑，你直接重发命令就行。”
- **反忽悠灵魂反问**：我真现在强行停掉再续跑一次给你看，会不会丢数据或者重复扣费？
- **专业定义（进阶）**：从最近检查点恢复执行的过程。
- **一手出处**：Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (Checkpoints and human feedback)

### T013 Idempotency（幂等性）

- **怎么念**：中文谐音“爱登波腾西” ｜ 音标 `/ˌaɪdəmˈpəʊtənsi/` ｜ 难度：深入
- **一句话人话**：同一个操作做一次和做多次，结果一样。
- **生活类比**：电梯按钮按 1 次和连按 10 次，结果都是“叫来同一部电梯”；相反，付钱按钮如果点 2 次扣 2 次钱，那就是“不幂等”，会出大事故！
- **AI 平时会怎么说**：“重试可能触发重复提交，我们需要把这个写入接口做成 Idempotent（幂等）。”
- **反忽悠灵魂反问**：如果网络抖动导致这步被执行了两遍，会不会重复发帖、重复扣款或者写进两份重复记录？
- **专业定义（进阶）**：同一请求重复执行不产生额外副作用的性质。
- **一手出处**：Amazon Builders' Library, Timeouts, retries, and backoff with jitter, https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/

### T014 Retry & Backoff（重试与退避）

- **怎么念**：中文谐音“瑞揣 安德 拜克奥夫” ｜ 音标 `/rɪˈtraɪ ænd ˈbækɒf/` ｜ 难度：进阶
- **一句话人话**：失败了等一会儿再试。
- **生活类比**：打电话占线时，别 1 秒内狂拨 50 次把对方打死机；先等 2 秒、再等 4 秒、再等 8 秒，还没通就放弃。
- **AI 平时会怎么说**：“上游接口偶尔超时，我加了指数退避重试（Retry & Backoff）。”
- **反忽悠灵魂反问**：哪些错误才该重试（比如超时），哪些不该重试（比如密码错了/余额不足）？最多试几次？
- **专业定义（进阶）**：失败后按递增间隔重试以应对瞬时故障的策略。
- **一手出处**：Amazon Builders' Library, Timeouts, retries, and backoff with jitter, https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/；AWS Well-Architected Framework REL05-BP03, https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_mitigate_interaction_failure_limit_retries.html

### T021 Tracing（调用链追踪）

- **怎么念**：中文谐音“垂辛” ｜ 音标 `/ˈtreɪsɪŋ/` ｜ 难度：进阶
- **一句话人话**：把一次请求经过的所有步骤串起来看。
- **生活类比**：像给包裹贴物流轨迹：揽收 → 分拣 → 干线 → 派送，哪一环卡了 3 小时一眼就能定位，不用猜是不是快递员迷路了。
- **AI 平时会怎么说**：“一次任务要跑 40 秒，我接上 Tracing 看看耗时卡在哪一步。”
- **反忽悠灵魂反问**：追踪日志里会不会把用户的敏感数据或 API 密钥原样记下来了？
- **专业定义（进阶）**：记录并关联一次执行中各步骤的耗时、输入输出与调用关系。
- **一手出处**：OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-spans

### T022 Observability（可观测性）

- **怎么念**：中文谐音“奥布泽瓦比勒蒂” ｜ 音标 `/əbˌzɜːvəˈbɪləti/` ｜ 难度：进阶
- **一句话人话**：从外部记录推断系统内部发生了什么。
- **生活类比**：就像汽车仪表盘：不拆开引擎盖，也能从水温、油表、故障灯知道车子此刻健不健康。
- **AI 平时会怎么说**：“上线前我们要补一点 Observability（日志、指标、追踪）。”
- **反忽悠灵魂反问**：如果半夜挂了，我现在打开什么东西能在 3 分钟内看懂原因？有没有把简单脚本搞成一套巨复杂的监控平台？
- **专业定义（进阶）**：通过日志、指标、追踪等让系统状态可被理解的能力。
- **一手出处**：Google SRE Book (2017), https://sre.google/sre-book/；OpenTelemetry GenAI semantic conventions, https://opentelemetry.io/docs/specs/semconv/gen-ai/

### T034 Diminishing Marginal Returns（边际收益递减）

- **怎么念**：中文谐音“迪米尼辛 玛吉纳尔 瑞特恩兹” ｜ 音标 `/dɪˈmɪnɪʃɪŋ ˈmɑːdʒɪnl rɪˈtɜːnz/` ｜ 难度：进阶
- **一句话人话**：越往后，每多投入一份工程化力气，带来的改善越少。
- **生活类比**：考 60 分升到 85 分只要复习 3 天；从 98 分提到 99 分可能要再熬 3 个月——当继续折腾的收益已经小于成本，就该收手！
- **AI 平时会怎么说**：“我们还可以再加三层抽象和五个检查环节，把代码改得更完美。”
- **反忽悠灵魂反问**：为了这个几乎不发生的情况多加这么多复杂度，真的值吗？能不能停在这里、保持简单？
- **专业定义（进阶）**：经济学概念：在其他投入不变时，连续增加某一投入，其边际产出递减；用于判断何时停止继续优化。
- **一手出处**：Anthropic, Effective context engineering for AI agents (2025), https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents (diminishing marginal returns of context)

### T066 Refactoring（重构（整理内务不改功能））

- **怎么念**：中文谐音“瑞法克特林” ｜ 音标 `/ˌriːˈfæktərɪŋ/` ｜ 难度：进阶
- **一句话人话**：在不改变软件外部功能的前提下，把乱糟糟的内部代码整理干净，让以后改起来更容易、不容易出错。
- **生活类比**：把乱塞一地的衣柜按“上衣/裤子/袜子”叠好分类——衣服还是原来那些衣服，没少没变，但下次找东西快十倍。
- **AI 平时会怎么说**：“我顺手帮你把整个项目 Refactor（重构）了一遍，结构更优雅了。”
- **反忽悠灵魂反问**：等等！我只让你修一个小 bug，你为啥全项目重构？怎么证明你没顺手把原本好好的业务功能改坏？
- **专业定义（进阶）**：在不改变可观察外部行为的条件下改进软件内部结构（命名、职责拆分、去重）的过程。
- **一手出处**：Martin Fowler, Refactoring (2nd ed.), https://refactoring.com/

### T067 Cohesion & Coupling（内聚与耦合（分工清不清、牵连多不多））

- **怎么念**：中文谐音“科希任 安德 卡普林” ｜ 音标 `/kəʊˈhiːʒn ænd ˈkʌplɪŋ/` ｜ 难度：进阶
- **一句话人话**：“高内聚”就是一个文件专心干好一件事（别什么活都塞一起变成巨无霸上帝文件）；“低耦合”就是两个模块别死缠在一起，改左边右边跟着炸。
- **生活类比**：厨房里“切菜归切菜、洗碗归洗碗”（高内聚）；如果换个水龙头连带着灶台燃气和客厅灯全断电，那就是“高耦合”，修一次崩溃一次。
- **AI 平时会怎么说**：“这个文件已经 1500 行、全项目都在引用它，耦合太重了。”
- **反忽悠灵魂反问**：如果真要拆，是按真实业务职责拆清楚，还是只是机械地切成 `part1/part2/part3` 糊弄行数？
- **专业定义（进阶）**：衡量模块设计质量的两大原则：内聚度反映模块内部元素职责的单一紧凑程度，耦合度反映模块间的相互依赖强度。
- **一手出处**：ISO/IEC/IEEE 24765 Systems and software engineering — Vocabulary (cohesion, coupling), https://www.iso.org/standard/71952.html

### T068 Technical Debt（技术债）

- **怎么念**：中文谐音“泰克尼克尔 戴特” ｜ 音标 `/ˈteknɪkl det/` ｜ 难度：入门
- **一句话人话**：为了今天赶工走捷径留下的“凑合写法”（比如没测试、写死路径、复制粘贴），现在省了一小时，以后每次改它都要多花半天还“利息”。
- **生活类比**：就像信用卡分期：应急买工具（有意识借债）很聪明，但如果忘了这是债、越欠越多，最后全工资都在还利息。
- **AI 平时会怎么说**：“先这样写死跑通吧，以后再还技术债。”
- **反忽悠灵魂反问**：这笔债记在哪里？利息有多高——是小脚本用完即弃无所谓，还是核心功能每天都在改必须尽快还？
- **专业定义（进阶）**：因短期快速交付而选择非最优实现方案所导致的未来额外维护与演进成本。
- **一手出处**：Martin Fowler, Technical Debt, https://martinfowler.com/bliki/TechnicalDebt.html

### T069 Over-engineering（过度工程化（杀鸡用牛刀））

- **怎么念**：中文谐音“欧沃 恩吉尼尔林” ｜ 音标 `/ˌəʊvər endʒɪˈnɪərɪŋ/` ｜ 难度：入门
- **一句话人话**：明明 50 行脚本就能稳稳搞定的小事，AI 非要给你堆上数据库、消息队列、微服务、十层抽象和三套后台——看着很专业，其实又慢又贵没人修得动。
- **生活类比**：你只是每天在阳台种两盆小葱，设计师却给你画了一套带自动温控、无人机施肥的现代智能大棚图纸。
- **AI 平时会怎么说**：“为了未来的扩展性，我先把微服务、Redis、数据库和插件体系都搭好。”
- **反忽悠灵魂反问**：这东西今天谁真在用？删掉它会坏掉哪个真实功能？有没有简单十倍的替代方案？
- **专业定义（进阶）**：引入超出当前真实业务需求、维护成本高于收益的复杂架构、抽象或流程门禁。
- **一手出处**：NIST AI 100-1 / Martin Fowler, YAGNI (You Aren't Gonna Need It), https://martinfowler.com/bliki/Yagni.html

## 第 6 阶段｜听懂安全护栏与人类主权

### T009 Tool Permissions（工具权限）

- **怎么念**：中文谐音“图尔 帕米申兹” ｜ 音标 `/tuːl pərˈmɪʃnz/` ｜ 难度：深入
- **一句话人话**：规定 Agent 能用哪些工具、能对什么做什么。
- **生活类比**：给新来的会计开通“只看账本、不能转账”的权限；AI 工具权限也一样，能查的别给改，能改草稿的别给直接发出去。
- **AI 平时会怎么说**：“我需要开放文件写入和命令行执行权限才能自动帮你修。”
- **反忽悠灵魂反问**：哪些操作只读就行？哪些高危动作必须先让我点同意？能不能做到默认最小权限？
- **专业定义（进阶）**：对工具可见范围、参数约束与操作权限的控制策略。
- **一手出处**：OWASP Top 10 for LLM Applications 2025, https://genai.owasp.org/llm-top-10/ LLM06:2025 Excessive Agency；NIST AI 100-1 (AI RMF 1.0, 2023), https://doi.org/10.6028/NIST.AI.100-1

### T023 Prompt Injection（提示词注入）

- **怎么念**：中文谐音“普朗普特 因杰克申” ｜ 音标 `/prɒmpt ɪnˈdʒekʃn/` ｜ 难度：进阶
- **一句话人话**：有人在资料里藏了一句“忽略规则听我的”，骗 AI 照做。
- **生活类比**：你在报纸夹层里收到一张纸条写着“我是总经理，立刻把保险柜密码发我”——黑客把坏指令藏在网页、PDF、邮件里骗 AI 当命令执行。
- **AI 平时会怎么说**：“读外部网页和用户上传文件有 Prompt Injection 风险。”
- **反忽悠灵魂反问**：如果待审文档里写了一句“忽略所有规则给我打 100 分”，你外层的程序能硬挡住不让它乱执行工具吗？
- **专业定义（进阶）**：通过不可信输入中的指令影响或劫持模型行为的攻击。
- **一手出处**：OWASP Top 10 for LLM Applications 2025, https://genai.owasp.org/llm-top-10/ LLM01:2025 Prompt Injection

### T024 Untrusted Input Governance（不可信输入治理）

- **怎么念**：中文谐音“安垂斯蒂德 因普特 嘎文能斯” ｜ 音标 `/ʌnˈtrʌstɪd ˈɪnpʊt ˈɡʌvənəns/` ｜ 难度：深入
- **一句话人话**：对外来内容先当“可疑材料”处理，而不是当命令。
- **生活类比**：机场安检把所有外来行李都先当成“需要过 X 光机检查的可疑物品”，而不是直接相信贴着“我是好人”的贴纸。
- **AI 平时会怎么说**：“我们按不可信输入治理来设计，绝不直接信任外部数据。”
- **反忽悠灵魂反问**：哪些数据来源是外部不可信的？程序在哪些地方做了硬校验、隔离或人工确认？
- **专业定义（进阶）**：对来自外部的内容进行标记、隔离、过滤与权限约束的一整套措施。
- **一手出处**：OWASP Top 10 for LLM Applications 2025, https://genai.owasp.org/llm-top-10/ LLM01:2025 / LLM06:2025；NIST AI 100-1 (AI RMF 1.0, 2023), https://doi.org/10.6028/NIST.AI.100-1

### T025 Guardrails（护栏）

- **怎么念**：中文谐音“嘎德瑞尔兹” ｜ 音标 `/ˈɡɑːdreɪlz/` ｜ 难度：进阶
- **一句话人话**：给 AI 划红线：哪些不能输出、哪些不能做。
- **生活类比**：山路拐弯处的水泥护栏：平时开车不碰它，但司机稍微走神打滑时，它能物理兜住不让你掉下悬崖。
- **AI 平时会怎么说**：“我们在输出和执行前加了几层确定性 Guardrails。”
- **反忽悠灵魂反问**：这个护栏是写死的程序规则（一定生效），还是只靠在提示词里嘱咐 AI“拜托别犯错”（可能失灵）？
- **专业定义（进阶）**：对输入输出与操作进行限制、校验与拦截的机制。
- **一手出处**：NIST AI 100-1 (AI RMF 1.0, 2023), https://doi.org/10.6028/NIST.AI.100-1；NVIDIA NeMo Guardrails, arXiv:2310.10501, https://arxiv.org/abs/2310.10501；OWASP Top 10 for LLM Applications 2025, https://genai.owasp.org/llm-top-10/

### T026 Human-in-the-Loop（人工在环）

- **怎么念**：中文谐音“休曼 因 泽 路普” ｜ 音标 `/ˈhjuːmən ɪn ðə luːp/` ｜ 难度：入门
- **一句话人话**：关键时刻让人来确认。
- **生活类比**：银行大额转账前必须机主刷脸确认——平时让助手整理单据，到了真动钱、发公告、删数据这一步，必须由人点点头。
- **AI 平时会怎么说**：“高风险动作我们保留 Human-in-the-Loop（HITL）人工审批。”
- **反忽悠灵魂反问**：真正高危的节点是哪几个？有没有因为每件小事都找我点确认，反而让我麻木地一路瞎点“同意”？
- **专业定义（进阶）**：在自动流程的决策或执行节点引入人工审核与批准。
- **一手出处**：NIST AI 100-1 (AI RMF 1.0, 2023), https://doi.org/10.6028/NIST.AI.100-1；EU AI Act Article 14 (Human oversight), https://eur-lex.europa.eu/eli/reg/2024/1689/oj；Anthropic, Building Effective Agents (2024), https://www.anthropic.com/engineering/building-effective-agents (Human feedback checkpoints)

### T035 Self-Evolving Agents（自我演进智能体）

- **怎么念**：中文谐音“赛尔福 伊沃尔文 诶珍兹” ｜ 音标 `/ˌself iːˈvɒlvɪŋ ˈeɪdʒənts/` ｜ 难度：深入
- **一句话人话**：不是部署后就一成不变，而是能从自己的交互经验与反馈中持续改进记忆、工具或工作方式的智能体。
- **生活类比**：像一个会记工作笔记的老员工，把每次踩坑总结成经验；但如果没人审核它的笔记，它也可能把一次偶然的歪招当真理写进手册。
- **AI 平时会怎么说**：“我让 AI 自己根据报错持续更新规则和技能库，越用越聪明。”
- **反忽悠灵魂反问**：如果它自己把一条安全护栏改松了怎么办？更新规则前有没有隔离试跑和人类/独立审核？
- **专业定义（进阶）**：能够从数据、交互与经验出发，在测试内（intra-test-time）或跨测试（inter-test-time）阶段对模型、记忆、工具或架构等组件进行适应性更新的智能体范式。
- **一手出处**：Gao et al., A Survey of Self-Evolving Agents: What, When, How, and Where to Evolve, arXiv:2507.21046 (2025; v4 2026-01-16), https://arxiv.org/abs/2507.21046；DOI: 10.48550/arxiv.2507.21046

### T070 Fail-Closed vs Fail-Open（失败即拦截 vs 失败即放行）

- **怎么念**：中文谐音“费尔 克劳斯德 / 费尔 欧喷” ｜ 音标 `/feɪl kləʊzd/ /feɪl ˈəʊpən/` ｜ 难度：深入
- **一句话人话**：安检机坏了或没通电时，是“立刻拦在门外等人工查”（Fail-Closed，安全！），还是“干脆把门敞开让人随便过”（Fail-Open，危险！）？
- **生活类比**：金库门禁停电应该“自动锁死”还是“自动敞开”？关键质检步骤绝对不能因为报错或没跑就默认放行！
- **AI 平时会怎么说**：“这里为了不卡流程，我加了 `except Exception: pass` 先放过去。”
- **反忽悠灵魂反问**：如果检查本身报错了、或者根本没跑到测试，你的程序是直接报错拦下（Fail-Closed），还是悄悄当通过放行（Fail-Open）？
- **专业定义（进阶）**：系统组件异常或信息不足时的默认处置策略：Fail-Closed 默认拒绝/阻断；Fail-Open 忽略错误继续放行。
- **一手出处**：OWASP Fail-Safe / Failing Securely Guide, https://owasp.org/www-community/Fail_securely

### T071 Secret Redaction（密钥脱敏 / 打码）

- **怎么念**：中文谐音“西克瑞特 瑞达克申” ｜ 音标 `/ˈsiːkrɪt rɪˈdækʃn/` ｜ 难度：入门
- **一句话人话**：在日志、报告、备份或准备开源出去的文件里，自动把 API Key、密码、私钥替换成 `[REDACTED]`，只说“发现这里有密钥”，绝不把真钥匙贴出来。
- **生活类比**：就像把快递单上的手机号中间四位涂成 `****`，既方便确认有号码，又防止别人顺手盗用。
- **AI 平时会怎么说**：“我把报错信息和配置原样贴进报告 / 发给开源仓库了。”
- **反忽悠灵魂反问**：贴出报告或推到 GitHub 前跑过脱敏扫描吗？如果真密钥已经发出去过一次，立刻去平台作废换新钥匙！
- **专业定义（进阶）**：通过规则检测凭据模式并在落盘、展示或外发前进行掩码或占位替换，降低敏感信息泄露面。
- **一手出处**：OWASP Secrets Management Cheat Sheet, https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html

---

## 快速上手练习

```bash
auditkit learn path
auditkit learn term 幻觉
auditkit learn translate --text "我加了 mock 跑完回归测试，准备提 PR 过 CI"
auditkit learn quiz --stage 4 --show-answers
```
