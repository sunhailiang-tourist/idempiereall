-- 残留英文清理
BEGIN;

-- 1) 菜单/窗口名去英文
UPDATE adempiere.ad_menu_trl SET name='生产工单', istranslated='Y' WHERE ad_language='zh_CN' AND ad_menu_id=53055;
UPDATE adempiere.ad_menu_trl SET name='MRP 明细（旧版）', istranslated='Y' WHERE ad_language='zh_CN' AND ad_menu_id=53039;
UPDATE adempiere.ad_window_trl SET name='生产工单', istranslated='Y' WHERE ad_language='zh_CN' AND ad_window_id=53009;

-- 2) v13 新增核心顶级菜单（Gitee v10 包未覆盖）
UPDATE adempiere.ad_menu_trl SET name='成本中心', istranslated='Y' WHERE ad_language='zh_CN' AND ad_menu_id=200232;
UPDATE adempiere.ad_menu_trl SET name='部门', istranslated='Y' WHERE ad_language='zh_CN' AND ad_menu_id=200233;
UPDATE adempiere.ad_menu_trl SET name='密码重置令牌', istranslated='Y' WHERE ad_language='zh_CN' AND ad_menu_id=200255;

-- 3) 核心 Production 窗口（生产单（多产品）指向的窗口 191）
UPDATE adempiere.ad_window_trl SET name='生产单（多产品）', istranslated='Y' WHERE ad_language='zh_CN' AND ad_window_id=191;

-- 4) 元素补翻（v13 新元素：Department/Cost Center，之后字段可继承）
UPDATE adempiere.ad_element_trl ex SET name='部门', printname='部门', istranslated='Y'
FROM adempiere.ad_element e WHERE e.ad_element_id=ex.ad_element_id AND ex.ad_language='zh_CN' AND e.name='Department';
UPDATE adempiere.ad_element_trl ex SET name='成本中心', printname='成本中心', istranslated='Y'
FROM adempiere.ad_element e WHERE e.ad_element_id=ex.ad_element_id AND ex.ad_language='zh_CN' AND e.name='Cost Center';

-- 5) 字段翻译：从元素传播（有元素译名但字段未同步的）
UPDATE adempiere.ad_field_trl fx SET name=ex.name, description=ex.description, istranslated='Y'
FROM adempiere.ad_field f
JOIN adempiere.ad_column c ON c.ad_column_id=f.ad_column_id
JOIN adempiere.ad_element_trl ex ON ex.ad_element_id=c.ad_element_id AND ex.ad_language='zh_CN' AND ex.istranslated='Y'
WHERE fx.ad_field_id=f.ad_field_id AND fx.ad_language='zh_CN' AND (fx.istranslated<>'Y' OR fx.name=f.name);

-- 6) 字段翻译：缺 _trl 行的从主表克隆 + 元素译名
INSERT INTO adempiere.ad_field_trl (ad_field_id, ad_language, ad_client_id, ad_org_id, isactive, created, createdby, updated, updatedby, name, description, help, istranslated)
SELECT f.ad_field_id, 'zh_CN', f.ad_client_id, f.ad_org_id, 'Y', now(), 100, now(), 100,
  coalesce(ex.name, f.name), ex.description, f.help, CASE WHEN ex.ad_element_id IS NOT NULL THEN 'Y' ELSE 'N' END
FROM adempiere.ad_field f
JOIN adempiere.ad_column c ON c.ad_column_id=f.ad_column_id
LEFT JOIN adempiere.ad_element_trl ex ON ex.ad_element_id=c.ad_element_id AND ex.ad_language='zh_CN' AND ex.istranslated='Y'
WHERE NOT EXISTS (SELECT 1 FROM adempiere.ad_field_trl fx WHERE fx.ad_field_id=f.ad_field_id AND fx.ad_language='zh_CN');

-- 7) 字段翻译兜底：按英文名直接映射（元素本身也没译名的）
UPDATE adempiere.ad_field_trl fx SET name='部门', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Department';
UPDATE adempiere.ad_field_trl fx SET name='成本中心', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Cost Center';
UPDATE adempiere.ad_field_trl fx SET name='业务伙伴', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Business Partner';
UPDATE adempiere.ad_field_trl fx SET name='打印日期', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Date Printed';
UPDATE adempiere.ad_field_trl fx SET name='接收日期', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Date Received';
UPDATE adempiere.ad_field_trl fx SET name='直运', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Drop Shipment';
UPDATE adempiere.ad_field_trl fx SET name='体积', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Volume';
UPDATE adempiere.ad_field_trl fx SET name='重量', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Weight';
UPDATE adempiere.ad_field_trl fx SET name='承诺交货时间', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Promised Delivery Time';
UPDATE adempiere.ad_field_trl fx SET name='工作流', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Workflow';
UPDATE adempiere.ad_field_trl fx SET name='从 BOM 行复制', istranslated='Y'
FROM adempiere.ad_field f WHERE f.ad_field_id=fx.ad_field_id AND fx.ad_language='zh_CN' AND f.name='Copy BOM Lines From';

COMMIT;
