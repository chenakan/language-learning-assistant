"""C Tutor · C 语言智能助教 · 假数据。

接口未通时全部走这里，保证页面先能跑通、闭环可演示。
字段与 docs/interface-contract.md 及 判题引擎 Dify 编排（意图识别→工具分支）保持一致。
"""

# ---------- 知识点体系（与团队标准 knowledge_ids.json 对齐，唯一数据源） ----------
# 数据来自团队维护的 knowledge_ids_standardized.md，落地为 knowledge_ids.json。
# 前端只读这份 JSON，不再手写一套，避免两边不一致。

import json as _json
import os as _os

_KB_FILE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "knowledge_ids.json")
with open(_KB_FILE, encoding="utf-8") as _f:
    _KB = _json.load(_f)

CHAPTERS = {}
for _item in _KB:
    CHAPTERS.setdefault(_item["chapter"], []).append(_item["id"])

KNOWLEDGE_POINTS = {_item["id"]: {"name": _item["name"], "chapter": _item["chapter"]} for _item in _KB}

KNOWLEDGE_IDS = list(KNOWLEDGE_POINTS.keys())

# 旧 ID（v9 之前前端自拟）→ 团队标准 ID，用于兼容历史数据与缓存
LEGACY_ID_MAP = {
    "basic.data_types": "basics.data.type",
    "basic.variables": "basics.variable.init",
    "basic.operators": "basics.operator.precedence",
    "basic.io": "basics.format.io",
    "basic.cast": "basics.type.conversion",
    "flow.if_switch": "control.if.else",
    "flow.loops": "control.for.boundary",
    "flow.nested": "control.nested.loop",
    "array.out_of_bounds": "array.out.of.bounds",
    "string.basic": "string.termination",
    "func.basic": "func.declaration",
    "func.params": "func.pass.by.value",
    "pointer.array_relation": "pointer.array.relation",
    "memory.malloc_free": "memory.malloc.free",
    "struct.basic": "struct.array",
    "file.basic": "file.open.mode",
    "preproc.macro": "preprocessor.macro",
    "preproc.include": "preprocessor.header.guard",
    "stdlib.common": "stdlib.formatted.io",
}


def normalize_kid(kid: str) -> str:
    """把旧 ID 映射到标准 ID；已是标准 ID 或无法识别时原样返回。"""
    if not kid:
        return ""
    kid = str(kid).strip()
    if kid in KNOWLEDGE_POINTS:
        return kid
    return LEGACY_ID_MAP.get(kid, kid)


def is_valid_kid(kid: str) -> bool:
    return normalize_kid(kid) in KNOWLEDGE_POINTS

# ---------- 种子题库（字段对齐方案 §6.4） ----------
# type: choice（选择）/ output_predict（输出预测，带 code）
_FALLBACK_QUESTIONS = [
    {
        "id": "q_basic_001", "knowledge_id": "basics.variable.init", "type": "choice",
        "stem": "下列哪个是合法的 C 语言变量名？",
        "options": ["_count", "2ndPlace", "my-var", "float"], "answer": "A",
        "explanation": "变量名只能由字母、数字、下划线组成，且不能以数字开头，不能用关键字。float 是关键字。",
        "difficulty": 1,
    },
    {
        "id": "q_basic_002", "knowledge_id": "basics.format.io", "type": "choice",
        "stem": "scanf(\"%d\", a); 忘记写 & 会发生什么？",
        "options": ["把输入写到地址 a 处，未定义行为", "编译直接报错", "自动等价于 &a", "什么也不发生"],
        "answer": "A",
        "explanation": "scanf 第二个参数需要指针。传变量值会被当成地址解引用，属于未定义行为，可能崩溃。",
        "difficulty": 2,
    },
    {
        "id": "q_flow_001", "knowledge_id": "control.if.else", "type": "choice",
        "stem": "if (a = 2) { ... } 这个判断的结果是？",
        "options": ["恒为真（赋值后 a=2 非 0）", "恒为假", "比较 a 是否等于 2", "编译错误"],
        "answer": "A",
        "explanation": "= 是赋值，表达式值为 2（非 0 即真）。想比较应写 ==。这是 C 语言最高频错误之一。",
        "difficulty": 1,
    },
    {
        "id": "q_array_001", "knowledge_id": "array.out.of.bounds", "type": "choice",
        "stem": "int a[5]; 下列哪个访问越界？",
        "options": ["a[0]", "a[4]", "a[5]", "a[1]"], "answer": "C",
        "explanation": "长度 5 的数组合法下标是 0~4，a[5] 越界。C 不做边界检查，越界是未定义行为。",
        "difficulty": 1,
    },
    {
        "id": "q_array_002", "knowledge_id": "array.basic", "type": "output_predict",
        "stem": "这段代码输出什么？",
        "code": "int a[5] = {1, 2, 3};\nprintf(\"%d %d\\n\", a[2], a[4]);",
        "options": [], "answer": "3 0",
        "explanation": "初始化列表不足时其余元素补 0，所以 a={1,2,3,0,0}，a[2]=3，a[4]=0。",
        "difficulty": 2,
    },
    {
        "id": "q_string_001", "knowledge_id": "string.termination", "type": "output_predict",
        "stem": "这段代码输出什么？",
        "code": "char s[] = \"hi\";\nprintf(\"%zu %zu\\n\", sizeof(s), strlen(s));",
        "options": [], "answer": "3 2",
        "explanation": "sizeof 算整个数组大小（含结尾 '\\0'）=3；strlen 数到 '\\0' 为止 =2。",
        "difficulty": 2,
    },
    {
        "id": "q_func_001", "knowledge_id": "func.pass.by.value", "type": "choice",
        "stem": "函数参数传值时，在函数内修改形参，实参会变吗？",
        "options": ["不会，形参是实参的副本", "会跟着变", "取决于返回值", "编译器决定"],
        "answer": "A",
        "explanation": "C 语言默认传值：形参拿到的是副本。想在函数内改外部变量，需传指针（传址）。",
        "difficulty": 1,
    },
    {
        "id": "q_pointer_001", "knowledge_id": "pointer.basic", "type": "choice",
        "stem": "表达式 &a 的含义是？",
        "options": ["取变量 a 的地址", "取 a 的值", "a 的别名", "声明指针"],
        "answer": "A",
        "explanation": "& 是取地址运算符；* 在声明中表示指针，在表达式中是解引用。&a 的类型是 int*。",
        "difficulty": 1,
    },
    {
        "id": "q_pointer_002", "knowledge_id": "pointer.array.relation", "type": "output_predict",
        "stem": "这段代码输出什么？",
        "code": "int a[3] = {10, 20, 30};\nint *p = a;\nprintf(\"%d %d\\n\", *p + 1, *(p + 1));",
        "options": [], "answer": "11 20",
        "explanation": "*p+1 先解引用再加 1 = 11；*(p+1) 是 a[1] = 20。注意两者含义完全不同。",
        "difficulty": 2,
    },
    {
        "id": "q_mem_001", "knowledge_id": "memory.malloc.free", "type": "choice",
        "stem": "malloc 申请的内存用完不 free，会导致？",
        "options": ["内存泄漏", "编译错误", "程序立即崩溃", "自动回收"],
        "answer": "A",
        "explanation": "堆内存不会自动回收，忘记 free 就泄漏；程序结束前泄漏的内存无法再使用。valgrind 可检测。",
        "difficulty": 1,
    },
    {
        "id": "q_preproc_001", "knowledge_id": "preprocessor.macro", "type": "output_predict",
        "stem": "这段代码输出什么？",
        "code": "#define SQ(x) x*x\nprintf(\"%d\\n\", SQ(1+2));",
        "options": [], "answer": "5",
        "explanation": "宏是文本替换：SQ(1+2) 展开为 1+2*1+2 = 5，不是 9。带参宏应加括号：#define SQ(x) ((x)*(x))。",
        "difficulty": 3,
    },
    {
        "id": "q_struct_001", "knowledge_id": "struct.array", "type": "choice",
        "stem": "结构体指针 p 访问成员 name 的正确写法是？",
        "options": ["p->name", "p.name", "p::name", "*p.name"],
        "answer": "A",
        "explanation": "指针用 ->，变量用 .。p->name 等价于 (*p).name。",
        "difficulty": 1,
    },
]

# ---------- 题库（唯一数据源：仓库根 data/question_reviewed_86.json） ----------
# 仓库里只保留 data/question_reviewed_86.json 一份，避免两份题库各自漂移。
# - 容器：构建时把 data 那份复制成同目录 questions.json，这里优先读到它
# - 本地开发：没有 questions.json 时读仓库根 data/ 那份
# - 都没有 / 解析失败：回退内置 12 题，保证页面永远能跑
# 注意：app/data/ 是运行库目录（.gitignore 已忽略），题库不能放在那里，否则不会进仓库。
_BASE_DIR = _os.path.dirname(_os.path.abspath(__file__))
_REPO_ROOT = _os.path.dirname(_BASE_DIR)
_QUESTION_FILES = [
    _os.path.join(_BASE_DIR, "questions.json"),                          # 容器内构建产物
    _os.path.join(_REPO_ROOT, "data", "question_reviewed_86.json"),      # 仓库根 data/（唯一数据源，提交进仓库）
    _os.path.join(_BASE_DIR, "data", "question_reviewed_86.json"),       # 兼容旧布局（app/data/，已被 gitignore）
]


def _load_questions() -> list:
    """按候选路径读题库并校验。

    - 顶层可以是数组，也可以是 {"questions": [...]}
    - 缺 id / knowledge_id 的条目跳过
    - knowledge_id 归一化到标准 ID；不在白名单的条目跳过并计数
    """
    data, used = None, ""
    for path in _QUESTION_FILES:
        if not _os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                data = _json.load(f)
            used = path
            break
        except Exception as exc:
            print(f"[题库] {_os.path.basename(path)} 解析失败，试下一个：{exc}")
    if data is None:
        return [], ""

    if isinstance(data, dict):
        data = data.get("questions") or []
    if not isinstance(data, list):
        return [], ""

    out, skipped = [], 0
    for q in data:
        if not isinstance(q, dict):
            skipped += 1
            continue
        qid = str(q.get("id") or "").strip()
        kid = normalize_kid(str(q.get("knowledge_id") or "").strip())
        if not qid or kid not in KNOWLEDGE_POINTS:
            skipped += 1
            continue
        item = dict(q)
        item["id"] = qid
        item["knowledge_id"] = kid
        out.append(item)

    if skipped:
        print(f"[题库] {_os.path.basename(used)} 有 {skipped} 条被跳过（缺字段或知识点不在白名单）")
    return out, used


_loaded, _used_path = _load_questions()
QUESTIONS = _loaded or _FALLBACK_QUESTIONS
QUESTION_SOURCE = _os.path.relpath(_used_path, _BASE_DIR) if _loaded else "内置"


# ---------- 问答（对应 /api/chat，引用格式：引用：knowledge_id） ----------
MOCK_CHAT_ANSWERS = [
    {
        "keywords": ["指针", "数组名"],
        "followups": ["sizeof 数组和指针为什么不一样？", "指针做 p++ 时移动多少字节？", "数组传参后还能用 sizeof 求长度吗？"],
        "answer": (
            "**结论**：数组名在表达式中会「退化」为指向首元素的指针，但它不是指针变量——"
            "不能被赋值、不能做 ++，也没有自己的存储位置。\n\n"
            "**解释**\n"
            "- `int a[5]` 中的 `a` 代表整个数组；但在 `a[i]`、`a+1` 这类表达式中，`a` 自动转换为 `&a[0]`\n"
            "- 指针 `int *p = a;` 之后 `p++` 合法，`a++` 非法——数组名是地址常量\n"
            "- `sizeof(a)` 是整个数组的大小，`sizeof(p)` 只是指针大小（8 字节）\n\n"
            "```c\n"
            "int a[5] = {1,2,3,4,5};\n"
            "int *p = a;           /* p 指向 a[0] */\n"
            "printf(\"%d\\n\", *p);   /* 1 */\n"
            "printf(\"%d\\n\", p[2]); /* 3，指针也能用下标 */\n"
            "/* a = p;  编译错误！数组名不可赋值 */\n"
            "```\n\n"
            "**易错点**：把数组名当指针变量做 `a++`；把数组传进函数后在该函数里用 `sizeof` 求长度（拿到的是指针大小）。\n\n"
            "引用：pointer.basic, pointer.array_relation"
        ),
        "citations": [
            {"knowledge_id": "pointer.basic", "title": "指针与地址",
             "snippet": "指针变量存放的是地址；数组名在表达式中退化为首元素地址……"},
            {"knowledge_id": "pointer.array.relation", "title": "指针与数组的关系",
             "snippet": "p+i 等价于 &a[i]，*(p+i) 等价于 a[i]……"},
        ],
    },
    {
        "keywords": ["scanf", "&"],
        "followups": ["scanf 读字符串为什么不用 &？", "scanf 返回值有什么用？", "printf 和 scanf 的格式符有什么区别？"],
        "answer": (
            "**结论**：`scanf(\"%d\", &x)` 的 `&` 不能少——scanf 需要的是「存放位置的地址」，不是值。\n\n"
            "**解释**\n"
            "- 少写 `&`：scanf 把变量当前值当地址往里写，未定义行为，常表现为崩溃或变量被莫名改掉\n"
            "- 数组名本身已是地址：`scanf(\"%s\", s)` 不用加 `&`\n\n"
            "```c\n"
            "int x;\n"
            "scanf(\"%d\", &x);   /* 正确 */\n"
            "scanf(\"%d\", x);    /* 错误：未定义行为 */\n"
            "```\n\n"
            "**易错点**：调试时变量「值突然变成奇怪的大数」，先检查是不是 scanf 忘了 `&`。\n\n"
            "引用：basic.io"
        ),
        "citations": [
            {"knowledge_id": "basics.format.io", "title": "printf 与 scanf",
             "snippet": "scanf 的参数必须是地址（指针），普通变量需用 & 取地址……"},
        ],
    },
    {
        "keywords": ["malloc", "free", "内存"],
        "followups": ["free 之后再 free 会怎样？", "malloc 返回 NULL 该怎么处理？", "栈和堆的区别是什么？"],
        "answer": (
            "**结论**：`malloc` 从堆上申请内存，用完必须 `free`，且指针要置 NULL 防野指针。\n\n"
            "**解释**\n"
            "- `int *p = malloc(n * sizeof(int));` 返回 `void*`，C 中可隐式转换\n"
            "- 忘 `free` → 内存泄漏；`free` 后继续用 → 悬垂指针（未定义行为）\n"
            "- `free(NULL)` 是安全的，所以释放后习惯写 `p = NULL;`\n\n"
            "```c\n"
            "int *p = malloc(4 * sizeof(int));\n"
            "if (p == NULL) return 1;      /* 必须判空 */\n"
            "p[0] = 42;\n"
            "free(p);\n"
            "p = NULL;                     /* 防悬垂指针 */\n"
            "```\n\n"
            "**易错点**：`malloc(4)` 只申请 4 字节却当 int 数组用；重复 free 同一指针也是未定义行为。\n\n"
            "引用：memory.malloc_free, pointer.dangling"
        ),
        "citations": [
            {"knowledge_id": "memory.malloc.free", "title": "malloc/free 动态内存",
             "snippet": "堆内存生命周期由程序员管理，申请与释放必须配对……"},
            {"knowledge_id": "pointer.dangling", "title": "野指针与悬垂指针",
             "snippet": "free 后指针仍保留旧地址，继续解引用是未定义行为……"},
        ],
    },
    {
        "keywords": ["越界", "下标"],
        "followups": ["怎么避免循环里写错边界？", "越界写为什么不一定马上崩？", "二维数组的下标怎么算？"],
        "answer": (
            "**结论**：C 语言不做数组边界检查，长度 n 的数组合法下标是 0 到 n-1，`a[n]` 就是越界。\n\n"
            "**解释**\n"
            "- 越界读：读到相邻内存的垃圾值\n"
            "- 越界写：破坏相邻变量，可能当时不崩、后面莫名出错——最难查的 bug 之一\n"
            "- 循环条件写成 `i <= n` 是最常见原因\n\n"
            "```c\n"
            "int a[5];\n"
            "for (int i = 0; i < 5; i++)   /* 别写 i <= 5 */\n"
            "    a[i] = i;\n"
            "```\n\n"
            "**易错点**：把「最大下标」当成「元素个数」；用变量当长度时没核对来源。\n\n"
            "引用：array.out_of_bounds"
        ),
        "citations": [
            {"knowledge_id": "array.out.of.bounds", "title": "数组越界访问",
             "snippet": "C 不做边界检查，越界访问属于未定义行为……"},
        ],
    },
]

MOCK_CHAT_DEFAULT = {
    "answer": (
        "（演示数据模式：该问题的定制回答尚未收录，接入真实编排后将由 RAG 检索 + 大模型生成。）\n\n"
        "目前可以先问这些高频问题：\n"
        "- 指针和数组名有什么区别？\n"
        "- scanf 忘写 & 会怎样？\n"
        "- malloc 和 free 怎么配对使用？\n"
        "- 数组为什么会越界？"
    ),
    "citations": [],
}

MOCK_REFUSAL = {
    "answer": (
        "我是 C 语言学习助教，这个问题超出我的服务范围啦 😊\n\n"
        "试试问我指针、数组、函数、内存管理，或者说「帮我记录一道错题」「给我出几道练习题」。"
    ),
    "citations": [],
}

# ---------- 错题抽取（对应 /api/analyze_mistake，Mistake 结构与编排层一致） ----------
MOCK_MISTAKE_CASES = [
    {
        "keywords": ["越界", "a[5]", "下标"],
        "result": {
            "reason": "把最大下标当成了元素个数，循环条件写成 i<=n（审题不清）",
            "knowledge_id": "array.out.of.bounds",
        },
    },
    {
        "keywords": ["scanf", "&"],
        "result": {
            "reason": "scanf 第二个参数漏写取地址符 &，把变量值当地址写入（记忆偏差）",
            "knowledge_id": "basics.format.io",
        },
    },
    {
        "keywords": ["==", "赋值", "判断"],
        "result": {
            "reason": "把比较运算 == 写成了赋值 =，条件恒为真（概念混淆）",
            "knowledge_id": "control.if.else",
        },
    },
    {
        "keywords": ["野指针", "dangling", "free 后"],
        "result": {
            "reason": "free 之后继续使用原指针，访问已释放内存（概念混淆）",
            "knowledge_id": "pointer.dangling",
        },
    },
    {
        "keywords": ["malloc", "泄漏", "free"],
        "result": {
            "reason": "malloc 申请的内存没有 free，造成泄漏（方法选择错误）",
            "knowledge_id": "memory.malloc.free",
        },
    },
    {
        "keywords": ["递归"],
        "result": {
            "reason": "递归缺少终止条件，无限递归栈溢出（方法选择错误）",
            "knowledge_id": "func.recursion",
        },
    },
    {
        "keywords": ["宏", "#define"],
        "result": {
            "reason": "带参宏没加括号，文本替换后运算优先级出错（概念混淆）",
            "knowledge_id": "preprocessor.macro",
        },
    },
]

MOCK_MISTAKE_DEFAULT = {
    "reason": "解题步骤中某一步的条件使用不当（审题不清）",
    "knowledge_id": "",
}

# ---------- AI 出题（对应 /api/generate_question，字段与智能体编排一致） ----------
MOCK_GEN_QUESTIONS = {
    "pointer.basic": {
        "knowledge_id": "pointer.basic", "type": "choice",
        "stem": "int x = 10; int *p = &x; 则 *p 的值是？",
        "options": ["10", "x 的地址", "p 的地址", "不确定"],
        "answer": "A",
        "explanation": "p 存的是 x 的地址，*p 解引用得到 x 的值 10。",
        "difficulty": 1,
    },
    "array.out.of.bounds": {
        "knowledge_id": "array.out.of.bounds", "type": "choice",
        "stem": "int a[10]; 循环从 0 到 10 依次写 a[i]，会发生什么？",
        "options": ["a[10] 越界写入，未定义行为", "编译报错", "自动扩容", "没问题"],
        "answer": "A",
        "explanation": "合法下标 0~9，a[10] 越界。C 不检查边界，越界写可能破坏相邻内存。",
        "difficulty": 1,
    },
    "memory.malloc.free": {
        "knowledge_id": "memory.malloc.free", "type": "output_predict",
        "stem": "这段代码输出什么？",
        "code": "int *p = malloc(sizeof(int));\n*p = 7;\nprintf(\"%d\\n\", *p);\nfree(p);",
        "options": [], "answer": "7",
        "explanation": "malloc 申请 4 字节，*p 写入 7，打印 7，最后 free 释放。一次配对，无泄漏。",
        "difficulty": 2,
    },
    "basics.format.io": {
        "knowledge_id": "basics.format.io", "type": "choice",
        "stem": "要读入一个 double，正确的 scanf 调用是？",
        "options": ["scanf(\"%lf\", &d);", "scanf(\"%f\", &d);", "scanf(\"%lf\", d);", "scanf(\"%d\", &d);"],
        "answer": "A",
        "explanation": "double 用 %lf 且必须传地址 &d；%f 是 float，%d 是 int。",
        "difficulty": 2,
    },
    "control.if.else": {
        "knowledge_id": "control.if.else", "type": "choice",
        "stem": "if (x = 0) printf(\"A\"); else printf(\"B\"); 输出？",
        "options": ["B", "A", "AB", "编译错误"],
        "answer": "A",
        "explanation": "x=0 是赋值，表达式值为 0（假），走 else 输出 B。想判断相等要写 x == 0。",
        "difficulty": 2,
    },
    "string.termination": {
        "knowledge_id": "string.termination", "type": "output_predict",
        "stem": "这段代码输出什么？",
        "code": "char s[10] = \"abc\";\nprintf(\"%zu\\n\", strlen(s));",
        "options": [], "answer": "3",
        "explanation": "strlen 数到 '\\0' 为止，\"abc\" 长度 3（不含结束符）。",
        "difficulty": 1,
    },
}

MOCK_GEN_DEFAULT = {
    "knowledge_id": "", "type": "choice",
    "stem": "（演示数据未覆盖该知识点，此为占位题）下列说法正确的是？",
    "options": ["按定义逐条核对即可判断", "与定义相反的说法", "偷换概念的说法", "范围扩大化的说法"],
    "answer": "A",
    "explanation": "接入真实编排后将按知识点卡片动态生成。",
    "difficulty": 2,
}

# ---------- 演示数据（画像：指针/内存弱、基础语法强） ----------
DEMO_MISTAKES = [
    {"question": "int a[5]; 打印 a[5] 的值", "my_answer": "0", "correct_answer": "越界，未定义行为",
     "reason": "把最大下标当成元素个数（审题不清）", "knowledge_id": "array.out.of.bounds", "error_type": "审题不清", "created_at": "11-20"},
    {"question": "free(p) 之后又用了 *p", "my_answer": "继续用旧值", "correct_answer": "悬垂指针，未定义行为",
     "reason": "free 后指针仍指向旧地址（概念混淆）", "knowledge_id": "pointer.dangling", "error_type": "概念混淆", "created_at": "11-19"},
    {"question": "循环里 malloc 没有释放", "my_answer": "没管", "correct_answer": "每次泄漏 4 字节",
     "reason": "malloc/free 没有配对（方法选择错误）", "knowledge_id": "memory.malloc.free", "error_type": "方法选择错误", "created_at": "11-18"},
    {"question": "scanf(\"%d\", x) 少写了 &", "my_answer": "能编译", "correct_answer": "未定义行为，可能崩溃",
     "reason": "scanf 需要地址，漏写取地址符（记忆偏差）", "knowledge_id": "basics.format.io", "error_type": "记忆偏差", "created_at": "11-17"},
    {"question": "if (a = 2) 判断写成赋值", "my_answer": "以为是比较", "correct_answer": "恒为真",
     "reason": "= 与 == 混淆（概念混淆）", "knowledge_id": "control.if.else", "error_type": "概念混淆", "created_at": "11-16"},
]

DEMO_PRACTICE_RECORDS = [
    {"question_id": "q_basic_001", "knowledge_id": "basics.variable.init", "is_correct": True, "answered_at": "11-15 10:00"},
    {"question_id": "q_basic_002", "knowledge_id": "basics.format.io", "is_correct": False, "answered_at": "11-15 14:30"},
    {"question_id": "q_basic_002", "knowledge_id": "basics.format.io", "is_correct": True, "answered_at": "11-17 09:15"},
    {"question_id": "q_flow_001", "knowledge_id": "control.if.else", "is_correct": True, "answered_at": "11-16 16:40"},
    {"question_id": "q_array_001", "knowledge_id": "array.out.of.bounds", "is_correct": True, "answered_at": "11-17 11:20"},
    {"question_id": "q_array_002", "knowledge_id": "array.basic", "is_correct": True, "answered_at": "11-18 15:05"},
    {"question_id": "q_string_001", "knowledge_id": "string.termination", "is_correct": False, "answered_at": "11-18 10:45"},
    {"question_id": "q_func_001", "knowledge_id": "func.pass.by.value", "is_correct": True, "answered_at": "11-19 14:10"},
    {"question_id": "q_pointer_001", "knowledge_id": "pointer.basic", "is_correct": False, "answered_at": "11-19 09:50"},
    {"question_id": "q_pointer_001", "knowledge_id": "pointer.basic", "is_correct": False, "answered_at": "11-20 16:25"},
    {"question_id": "q_pointer_002", "knowledge_id": "pointer.array.relation", "is_correct": False, "answered_at": "11-20 11:35"},
    {"question_id": "q_mem_001", "knowledge_id": "memory.malloc.free", "is_correct": False, "answered_at": "11-20 15:15"},
    {"question_id": "q_struct_001", "knowledge_id": "struct.array", "is_correct": True, "answered_at": "11-20 10:05"},
]

DEMO_TREND = [
    {"日期": "11-15", "总体掌握度": 55},
    {"日期": "11-16", "总体掌握度": 58},
    {"日期": "11-17", "总体掌握度": 62},
    {"日期": "11-18", "总体掌握度": 60},
    {"日期": "11-19", "总体掌握度": 57},
    {"日期": "11-20", "总体掌握度": 54},
]

# ---------- 学习目标演示数据 ----------
DEMO_GOALS = [
    {
        "knowledge_id": "pointer.basic",
        "target_score": 80,
        "deadline_ts": 1795910400,
        "created_ts": 1795305600,
    },
    {
        "knowledge_id": "memory.malloc.free",
        "target_score": 75,
        "deadline_ts": 1795824000,
        "created_ts": 1795305600,
    },
]

# ---------- 错误类型（与 /api/grade 的 error_type 枚举一致） ----------
ERROR_TYPES = ("概念混淆", "审题不清", "计算失误", "方法选择错误", "记忆偏差")


def error_type_of(reason: str) -> str:
    """从错误原因文本中提取错误类型，识别不出返回"待分析"。"""
    for t in ERROR_TYPES:
        if t in (reason or ""):
            return t
    return "待分析"


# ---------- 学习建议（报告页 AI 建议的演示模板） ----------
SUGGESTIONS = {
    "pointer.basic": "先重看「指针与地址」卡片，把 & 和 * 各写 5 个小例子，再练 3 道选择题",
    "pointer.array.relation": "重点练 *(p+i) 与 a[i] 的等价转换，做 5 道输出预测题",
    "pointer.dangling": "记住口诀「free 后置 NULL」，把悬垂指针的 3 种典型代码各读一遍",
    "memory.malloc.free": "把 malloc→判空→使用→free→置 NULL 五步写成模板，默写 2 遍",
    "array.out.of.bounds": "循环边界默念「0 到 n-1」，把 i<=n 改成 i<n 的题重做 3 道",
    "basics.format.io": "整理 scanf 格式符表（%d/%f/%lf/%s），每个写一个正确示例",
    "control.if.else": "把 = 与 == 的混淆题集中重做 5 道，养成写完条件回读一遍的习惯",
    "string.termination": "对比记忆 sizeof 与 strlen：一个算容量含 '\\0'，一个数长度不含",
    "func.recursion": "先画递归调用树再写代码，从阶乘、斐波那契两个经典题入手",
    "preprocessor.macro": "记住「宏是文本替换」，带参宏必须加括号 ((x)*(x))，做 3 道展开题",
}

SUGGESTION_DEFAULT = "先看对应知识点卡片，再做 5 道针对性练习，错题及时归因入库"
