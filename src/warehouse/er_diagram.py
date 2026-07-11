"""
星型模式 ER 图生成模块
=========================================
生成数据仓库的实体关系图（ER 图），包括 PNG 图像和 Mermaid 标记文件。
展示以 fact_product_promotion 为中心的星型模式结构。
"""

from pathlib import Path

from src.utils.logger import get_logger

logger = get_logger()


# ============================================================
# 表结构定义
# ============================================================

# 中心事实表
FACT_TABLE = {
    'name': 'fact_product_promotion',
    'fields': [
        'promotion_fact_key (PK)',
        'product_key (FK)',
        'category_key (FK)',
        'merchant_key (FK)',
        'source_key (FK)',
        'price_level_key (FK)',
        'stock_status_key (FK)',
        'discount_type_key (FK)',
        'market_price',
        'promotion_price',
        'source_discount_rate',
        'calculated_discount_rate',
        'discount_amount',
        'discount_rate_difference',
        'price_reduction_rate',
        'stock_quantity',
        'market_price_parse_status',
        'promotion_price_parse_status',
        'discount_consistency_flag',
        'recommendation_missing_flag',
        'data_quality_flag',
        'source_row_number',
    ],
    'color': '#E74C3C',
}

# 维度表
DIM_TABLES = [
    {
        'name': 'dim_product',
        'fields': [
            'product_key (PK)',
            'product_natural_key',
            'product_name',
            'product_short_url',
            'purchase_button_text',
            'recommendation_reason',
            'recommendation_missing_flag',
            'etl_timestamp',
        ],
        'color': '#3498DB',
    },
    {
        'name': 'dim_category',
        'fields': [
            'category_key (PK)',
            'category_name',
            'category_source',
            'category_description',
        ],
        'color': '#2ECC71',
    },
    {
        'name': 'dim_merchant',
        'fields': [
            'merchant_key (PK)',
            'merchant_name',
            'merchant_missing_flag',
        ],
        'color': '#F39C12',
    },
    {
        'name': 'dim_source',
        'fields': [
            'source_key (PK)',
            'source_sheet',
            'source_file',
            'source_type',
        ],
        'color': '#9B59B6',
    },
    {
        'name': 'dim_price_level',
        'fields': [
            'price_level_key (PK)',
            'price_level_name',
            'min_price',
            'max_price',
            'lower_inclusive',
            'upper_inclusive',
            'sort_order',
        ],
        'color': '#1ABC9C',
    },
    {
        'name': 'dim_stock_status',
        'fields': [
            'stock_status_key (PK)',
            'stock_status',
            'status_description',
            'is_available',
        ],
        'color': '#E67E22',
    },
    {
        'name': 'dim_discount_type',
        'fields': [
            'discount_type_key (PK)',
            'discount_type',
            'discount_description',
            'is_numeric_discount',
        ],
        'color': '#34495E',
    },
]

# 外键关系（事实表 FK -> 维度表 PK）
RELATIONSHIPS = [
    ('product_key', 'dim_product', 'product_key'),
    ('category_key', 'dim_category', 'category_key'),
    ('merchant_key', 'dim_merchant', 'merchant_key'),
    ('source_key', 'dim_source', 'source_key'),
    ('price_level_key', 'dim_price_level', 'price_level_key'),
    ('stock_status_key', 'dim_stock_status', 'stock_status_key'),
    ('discount_type_key', 'dim_discount_type', 'discount_type_key'),
]


def _setup_chinese_font():
    """配置 matplotlib 中文字体，返回是否成功"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    chinese_fonts = ['SimHei', 'Microsoft YaHei', 'SimSun', 'FangSong']
    for font_name in chinese_fonts:
        try:
            plt.rcParams['font.sans-serif'] = [font_name, 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            # 测试字体
            fig_test, ax_test = plt.subplots(figsize=(1, 1))
            ax_test.text(0.5, 0.5, '测试', fontsize=10)
            fig_test.savefig(
                Path(__file__).parent / '__font_test.png',
                dpi=10,
            )
            plt.close(fig_test)
            Path(__file__).parent / '__font_test.png'
            import os
            os.remove(str(Path(__file__).parent / '__font_test.png'))
            logger.info(f"ER图使用中文字体: {font_name}")
            return True
        except Exception:
            continue

    logger.warning("未找到中文字体，ER图将使用默认字体")
    plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    return False


def generate_er_diagram_png(output_path: Path) -> None:
    """生成星型模式 ER 图 PNG 图像

    使用 matplotlib 绘制以 fact_product_promotion 为中心，
    7 个维度表环绕的星型模式 ER 图。

    参数
    ----
    output_path : Path
        输出 PNG 文件路径
    """
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    _setup_chinese_font()

    fig, ax = plt.subplots(figsize=(20, 16))
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 16)
    ax.axis('off')

    # --- 计算每个表的位置 ---
    # 事实表在中心
    fact_x, fact_y = 10, 8

    # 维度表环绕位置（角度偏移使布局更自然）
    dim_positions = [
        (10, 15),   # dim_product - 正上
        (17, 12),   # dim_category - 右上
        (17, 4),    # dim_merchant - 右下
        (10, 1),    # dim_source - 正下
        (3, 4),     # dim_price_level - 左下
        (3, 12),    # dim_stock_status - 左上
        (10, 15.5), # dim_discount_type - 顶上（稍偏移）
    ]
    # 重新调整位置避免重叠
    dim_positions = [
        (10, 15),   # dim_product - 正上
        (17, 11.5), # dim_category - 右上
        (17, 4.5),  # dim_merchant - 右下
        (10, 1),    # dim_source - 正下
        (3, 4.5),   # dim_price_level - 左下
        (3, 11.5),  # dim_stock_status - 左上
        (13, 14.5), # dim_discount_type - 右上内
    ]

    # --- 绘制连接线 ---
    for i, dim in enumerate(DIM_TABLES):
        dx, dy = dim_positions[i]
        # 从事实表到维度表的线
        ax.annotate(
            '',
            xy=(dx, dy),
            xytext=(fact_x, fact_y),
            arrowprops=dict(
                arrowstyle='->',
                color='#7F8C8D',
                lw=1.5,
                connectionstyle='arc3,rad=0.1',
            ),
        )

    # --- 绘制维度表 ---
    for i, dim in enumerate(DIM_TABLES):
        dx, dy = dim_positions[i]
        _draw_table_box(ax, dx, dy, dim['name'], dim['fields'], dim['color'],
                        width=4.5, field_fontsize=7)

    # --- 绘制事实表（最大，居中） ---
    _draw_table_box(ax, fact_x, fact_y, FACT_TABLE['name'], FACT_TABLE['fields'],
                    FACT_TABLE['color'], width=5.5, field_fontsize=6.5,
                    is_fact=True)

    plt.title('数据仓库星型模式 ER 图', fontsize=18, pad=20, weight='bold')

    # 图例
    fact_patch = mpatches.Patch(color=FACT_TABLE['color'], label='事实表')
    dim_patch = mpatches.Patch(color='#3498DB', label='维度表')
    legend = ax.legend(
        handles=[fact_patch, dim_patch],
        loc='lower center',
        bbox_to_anchor=(0.5, -0.02),
        ncol=2,
        fontsize=12,
        frameon=True,
    )

    plt.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close(fig)
    logger.info(f"ER 图已保存至: {output_path}")


def _draw_table_box(ax, cx: float, cy: float, title: str, fields: list,
                    color: str, width: float = 4.0, field_fontsize: int = 7,
                    is_fact: bool = False):
    """在指定位置绘制表框

    参数
    ----
    ax : matplotlib.axes.Axes
        坐标轴
    cx, cy : float
        框中心坐标
    title : str
        表名
    fields : list of str
        字段列表
    color : str
        表头颜色（十六进制）
    width : float
        框宽度
    field_fontsize : int
        字段字体大小
    is_fact : bool
        是否为事实表（事实表使用更大字体）
    """
    import matplotlib.pyplot as plt

    # 计算框高度
    line_height = 0.32
    header_height = 0.5
    total_height = header_height + len(fields) * line_height + 0.2

    # 框的左上角
    x0 = cx - width / 2
    y0 = cy - total_height / 2

    # 绘制表头背景
    header = plt.Rectangle(
        (x0, y0 + total_height - header_height),
        width, header_height,
        facecolor=color, edgecolor='black', linewidth=1.5,
    )
    ax.add_patch(header)

    # 绘制表体背景
    body = plt.Rectangle(
        (x0, y0),
        width, total_height - header_height,
        facecolor='white', edgecolor='black', linewidth=1.5,
    )
    ax.add_patch(body)

    # 表标题
    title_fs = 11 if is_fact else 10
    ax.text(
        cx, y0 + total_height - header_height / 2,
        title,
        ha='center', va='center',
        fontsize=title_fs, weight='bold', color='white',
    )

    # 字段文本
    for i, field in enumerate(fields):
        fy = y0 + total_height - header_height - (i + 0.5) * line_height
        is_key = '(PK)' in field or '(FK)' in field
        fw = 'bold' if is_key else 'normal'
        fc = '#2C3E50' if is_key else '#555555'
        ax.text(
            x0 + 0.2, fy,
            field,
            ha='left', va='center',
            fontsize=field_fontsize, weight=fw, color=fc,
        )


def generate_er_diagram_mermaid(output_path: Path) -> None:
    """生成 Mermaid 格式的 ER 图文件

    生成包含所有表和字段定义的 Mermaid markdown 文件，
    以及 FK -> PK 关系。

    参数
    ----
    output_path : Path
        输出 .md 文件路径
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    lines.append("# 数据仓库星型模式 ER 图\n")
    lines.append("```mermaid\n")
    lines.append("erDiagram\n")

    # --- 事实表 ---
    lines.append(f"    {FACT_TABLE['name']} {{\n")
    for field in FACT_TABLE['fields']:
        # 推断字段类型
        ft = _infer_field_type(field)
        lines.append(f"        {ft} {field}\n")
    lines.append("    }\n")

    # --- 维度表 ---
    for dim in DIM_TABLES:
        lines.append(f"    {dim['name']} {{\n")
        for field in dim['fields']:
            ft = _infer_field_type(field)
            lines.append(f"        {ft} {field}\n")
        lines.append("    }\n")

    # --- 关系 ---
    for fk_field, dim_name, pk_field in RELATIONSHIPS:
        lines.append(
            f"    {FACT_TABLE['name']} ||--o{{ {dim_name} : \"{fk_field} -> {pk_field}\"\n"
        )

    lines.append("```\n")
    lines.append("\n## 表说明\n")
    lines.append(f"- **中心事实表**: `{FACT_TABLE['name']}` - 记录商品促销信息\n")
    for dim in DIM_TABLES:
        lines.append(f"- **维度表**: `{dim['name']}` - {dim['fields'][0].split(' ')[0]} 属性\n")

    lines.append("\n## 外键关系\n")
    lines.append("| 事实表外键 | 关联维度表 | 关联主键 |\n")
    lines.append("|-----------|-----------|--------|\n")
    for fk_field, dim_name, pk_field in RELATIONSHIPS:
        lines.append(f"| {fk_field} | {dim_name} | {pk_field} |\n")

    with open(output_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)

    logger.info(f"Mermaid ER 图已保存至: {output_path}")


def _infer_field_type(field: str) -> str:
    """根据字段名推断 Mermaid 数据类型"""
    field_lower = field.lower()
    if '(PK)' in field:
        return 'int PK'
    elif '(FK)' in field:
        return 'int FK'
    elif 'key' in field_lower:
        return 'int'
    elif 'price' in field_lower or 'rate' in field_lower or 'amount' in field_lower:
        return 'float'
    elif 'quantity' in field_lower:
        return 'int'
    elif 'flag' in field_lower:
        return 'int'
    elif 'name' in field_lower or 'status' in field_lower or 'type' in field_lower:
        return 'string'
    elif 'url' in field_lower or 'text' in field_lower or 'reason' in field_lower:
        return 'string'
    elif 'description' in field_lower:
        return 'string'
    elif 'timestamp' in field_lower:
        return 'datetime'
    else:
        return 'string'
