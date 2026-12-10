# PU 涂抹器 V3｜五张主图提示词

画布 1000 × 1000 px，1:1。先绑定凯忠同批各色的正面、背面和侧沿实拍。现有采购表 B7 是对标缩略图，带印花，供查阅款型；实际用图按供货样品核对。每张先制底图，再用支持越南语重音的字体添加批准叠字。白底首图呈现实际商品正面。

卖点口径：工单的「không hao kem」用白色平滑 PU 面与乳液留在表面供推开的实拍表达。它需要吸收与转移量证据才能作为性能宣称。「không dính tay」优先用手穿背带、避免掌心直接取乳的操作来讲。只在同款实物的受控结果支持时审定表述。

## 01｜白底首图
- **asset_role** 白底首图
- **reference_product_image** 待补凯忠本批对应色实拍，KC-PUA-YEL
- **verified_facts** 工单 #55 与采购总表第 7 行记录：扁平椭圆 10 × 15 cm，光滑白色 PU 面，黄／红／绿背面及弹力手带。 规格和批次仍待同批样品核对。
- **composition** One yellow-back unit only, front face up on seamless neutral white. Rotate the oval diagonally with its smooth white face dominating the square. Show the complete outline and a shallow edge angle, separated from the ground by a soft contact shadow. Frame tightly with every edge clear and product coverage of at least sixty percent.
- **exact_vi_text** 空白
- **product_invariants** 白色平滑 PU 面、扁平椭圆，每片一条背面弹力手带。黄、红、绿按 SKU 对应。严禁手套款、指套、植绒或多孔洗脸海绵。
- **output_name** `images/main_01_hook.png`
- **验收** 使用黄色背面单件的正面实物参考，背面若不可见就由图 2 与 SKU 图交代。全件入镜、纯白底、无叠字、无化妆品瓶。

```text
CANONICAL PRODUCT LOCK: Match the approved Kai Zhong production sample. Keep the flat 10 by 15 cm oval silhouette, two-to-three width-to-length ratio, low edge profile and actual edge finish. The skin-contact face is smooth white PU. The reverse color is yellow, red or green according to the selected unit, with one broad elastic hand strap fixed at both ends. Preserve the actual strap width, position, attachment and hue for each sample, and the approved finish under neutral light.

One yellow-back unit only, front face up on seamless neutral white. Rotate the oval diagonally with its smooth white face dominating the square. Show the complete outline and a shallow edge angle, separated from the ground by a soft contact shadow. Frame tightly with every edge clear and product coverage of at least sixty percent.

NEGATIVE CONSTRAINTS: No mitt, glove, finger sleeve, hand pocket, second strap, handle, sponge pores, flocking, bristles, inflated rim, altered shape, added decoration, changed reverse hue, duplicated item, fabricated cream residue, simulated liquid behavior, lettering, numerals, adhesive decals, promotional emblems or translucent ownership marks.
```

## 02｜涂抹动作对照
- **asset_role** 涂抹动作对照
- **reference_product_image** 待补凯忠本批对应色实拍，KC-PUA-YEL
- **verified_facts** 工单 #55 与采购总表第 7 行记录：扁平椭圆 10 × 15 cm，光滑白色 PU 面，黄／红／绿背面及弹力手带。 规格和批次仍待同批样品核对。
- **composition** Use two recorded frames from the same session and angle. On the left, fingertips touch body lotion during hand application. On the right, the same adult uses one yellow-back oval pad, with fingers under the strap and the white face against the other forearm. Match lotion, dose, exposure and crop. Keep the lower margin clear.
- **exact_vi_text** TÁN KEM QUA MIẾNG BÔI
- **product_invariants** 白色平滑 PU 面、扁平椭圆，每片一条背面弹力手带。黄、红、绿按 SKU 对应。严禁手套款、指套、植绒或多孔洗脸海绵。
- **output_name** `images/main_02_compare.png`
- **验收** 同乳液同剂量、同光同机位，手指和手带接触真实。若没有有效对照，只使用右侧动作单幅。通过同条件手部残留实拍后，才审核是否可用「BỚT DÍNH KEM VÀO TAY」。

```text
CANONICAL PRODUCT LOCK: Match the approved Kai Zhong production sample. Keep the flat 10 by 15 cm oval silhouette, two-to-three width-to-length ratio, low edge profile and actual edge finish. The skin-contact face is smooth white PU. The reverse color is yellow, red or green according to the selected unit, with one broad elastic hand strap fixed at both ends. Preserve the actual strap width, position, attachment and hue for each sample, and the approved finish under neutral light.

Use two recorded frames from the same session and angle. On the left, fingertips touch body lotion during hand application. On the right, the same adult uses one yellow-back oval pad, with fingers under the strap and the white face against the other forearm. Match lotion, dose, exposure and crop. Keep the lower margin clear.

NEGATIVE CONSTRAINTS: No mitt, glove, finger sleeve, hand pocket, second strap, handle, sponge pores, flocking, bristles, inflated rim, altered shape, added decoration, changed reverse hue, duplicated item, fabricated cream residue, simulated liquid behavior, lettering, numerals, adhesive decals, promotional emblems or translucent ownership marks.
```

## 03｜单件与三色套装
- **asset_role** 单件与三色套装
- **reference_product_image** 待补凯忠本批对应色实拍，KC-PUA-YEL, KC-PUA-3CLR
- **verified_facts** 工单 #55 与采购总表第 7 行记录：扁平椭圆 10 × 15 cm，光滑白色 PU 面，黄／红／绿背面及弹力手带。 规格和批次仍待同批样品核对。
- **composition** Two clearly separated groups on a seamless pale neutral ground. The left group holds one yellow-back pad. The right group holds three equally sized pads, reverse sides up, ordered yellow, red, green. Keep all four outlines distinct and use identical scale and lighting. Leave clean space below both groups.
- **exact_vi_text** 1 MIẾNG / BỘ 3 MIẾNG
- **product_invariants** 白色平滑 PU 面、扁平椭圆，每片一条背面弹力手带。黄、红、绿按 SKU 对应。严禁手套款、指套、植绒或多孔洗脸海绵。
- **output_name** `images/main_03_bundle.png`
- **验收** 左组 1 黄是单件示例。右组只摆黄、红、绿各 1，后期两列分别叠字。单件另外两个颜色按各自 SKU 实拍绑定。

```text
CANONICAL PRODUCT LOCK: Match the approved Kai Zhong production sample. Keep the flat 10 by 15 cm oval silhouette, two-to-three width-to-length ratio, low edge profile and actual edge finish. The skin-contact face is smooth white PU. The reverse color is yellow, red or green according to the selected unit, with one broad elastic hand strap fixed at both ends. Preserve the actual strap width, position, attachment and hue for each sample, and the approved finish under neutral light.

Two clearly separated groups on a seamless pale neutral ground. The left group holds one yellow-back pad. The right group holds three equally sized pads, reverse sides up, ordered yellow, red, green. Keep all four outlines distinct and use identical scale and lighting. Leave clean space below both groups.

NEGATIVE CONSTRAINTS: No mitt, glove, finger sleeve, hand pocket, second strap, handle, sponge pores, flocking, bristles, inflated rim, altered shape, added decoration, changed reverse hue, duplicated item, fabricated cream residue, simulated liquid behavior, lettering, numerals, adhesive decals, promotional emblems or translucent ownership marks.
```

## 04｜PU 表面与尺寸
- **asset_role** PU 表面与尺寸
- **reference_product_image** 待补凯忠本批对应色实拍，KC-PUA-RED
- **verified_facts** 工单 #55 与采购总表第 7 行记录：扁平椭圆 10 × 15 cm，光滑白色 PU 面，黄／红／绿背面及弹力手带。 规格和批次仍待同批样品核对。
- **composition** Photograph one red-back pad from a shallow angle with the entire white oval face visible. Use soft side lighting to show the smooth finish and thin profile. Keep room along the long and short axes for dimension guides, and use a separate recorded close view if the attachment needs to be shown.
- **exact_vi_text** MẶT PU LÁNG / 10 × 15 CM
- **product_invariants** 白色平滑 PU 面、扁平椭圆，每片一条背面弹力手带。黄、红、绿按 SKU 对应。严禁手套款、指套、植绒或多孔洗脸海绵。
- **output_name** `images/main_04_detail.png`
- **验收** 尺量确认后再标 10 × 15 cm，标线对准椭圆最大长、宽；默认只上「MẶT PU LÁNG」。不使用水珠或乳液流动模拟吸收率。

```text
CANONICAL PRODUCT LOCK: Match the approved Kai Zhong production sample. Keep the flat 10 by 15 cm oval silhouette, two-to-three width-to-length ratio, low edge profile and actual edge finish. The skin-contact face is smooth white PU. The reverse color is yellow, red or green according to the selected unit, with one broad elastic hand strap fixed at both ends. Preserve the actual strap width, position, attachment and hue for each sample, and the approved finish under neutral light.

Photograph one red-back pad from a shallow angle with the entire white oval face visible. Use soft side lighting to show the smooth finish and thin profile. Keep room along the long and short axes for dimension guides, and use a separate recorded close view if the attachment needs to be shown.

NEGATIVE CONSTRAINTS: No mitt, glove, finger sleeve, hand pocket, second strap, handle, sponge pores, flocking, bristles, inflated rim, altered shape, added decoration, changed reverse hue, duplicated item, fabricated cream residue, simulated liquid behavior, lettering, numerals, adhesive decals, promotional emblems or translucent ownership marks.
```

## 05｜身体乳使用场景
- **asset_role** 身体乳使用场景
- **reference_product_image** 待补凯忠本批对应色实拍，KC-PUA-GRN
- **verified_facts** 工单 #55 与采购总表第 7 行记录：扁平椭圆 10 × 15 cm，光滑白色 PU 面，黄／红／绿背面及弹力手带。 规格和批次仍待同批样品核对。
- **composition** Daylit vanity, square crop. Use a recorded interaction with one green-back oval pad moving across an adult forearm. The green reverse and fingers under the elastic strap should face the camera. Keep skin finish natural and the lower margin clear. Do not include branded containers or depict measured performance.
- **exact_vi_text** TÁN SỮA DƯỠNG THỂ
- **product_invariants** 白色平滑 PU 面、扁平椭圆，每片一条背面弹力手带。黄、红、绿按 SKU 对应。严禁手套款、指套、植绒或多孔洗脸海绵。
- **output_name** `images/main_05_trust.png`
- **验收** 使用实拍动作原帧，绿背手带与白面边缘可辨。场景只放一片扑，无假肤效、认证、发货时效贴片。

```text
CANONICAL PRODUCT LOCK: Match the approved Kai Zhong production sample. Keep the flat 10 by 15 cm oval silhouette, two-to-three width-to-length ratio, low edge profile and actual edge finish. The skin-contact face is smooth white PU. The reverse color is yellow, red or green according to the selected unit, with one broad elastic hand strap fixed at both ends. Preserve the actual strap width, position, attachment and hue for each sample, and the approved finish under neutral light.

Daylit vanity, square crop. Use a recorded interaction with one green-back oval pad moving across an adult forearm. The green reverse and fingers under the elastic strap should face the camera. Keep skin finish natural and the lower margin clear. Do not include branded containers or depict measured performance.

NEGATIVE CONSTRAINTS: No mitt, glove, finger sleeve, hand pocket, second strap, handle, sponge pores, flocking, bristles, inflated rim, altered shape, added decoration, changed reverse hue, duplicated item, fabricated cream residue, simulated liquid behavior, lettering, numerals, adhesive decals, promotional emblems or translucent ownership marks.
```
