#!/usr/bin/env python3
"""Multi-Archetype Viral Short-Video Framework Library + Dynamic Loader.

Solves the 'fixed 5-beat template fatigue' problem by providing 12 genuinely distinct e-commerce
short-video structures varying in:
  - Total duration (12s flash impulse -> 16s rapid montage -> 23s 3-step tutorial)
  - Visual cut density (1.2s rapid multi-creator montage cuts vs 3.5s narrative shots)
  - Narrative hook psychology (reverse proof-first, safety stress-test, price anchor, couple combo, etc.)
  - Fine-grained visual subtag targeting (safetest, brow, fuzz, stubble, dualhead, twopack, hairproof, oldpain)

Also merges any AI-cloned frameworks saved in products/<sku>/viral_frameworks.json!
"""
from __future__ import annotations

import json
from pathlib import Path
import random


BUILTIN_EYEBROW_FRAMEWORKS: list[dict] = [
    {
        "id": "fw01_flash_12s_impulse",
        "archetype": "极速12秒低价暴击流 (4短拍高完播)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Chỉ mười bảy nghìn một cây dao cạo hai đầu xịn cỡ này tin nổi không?",
                "Đừng lướt qua, ba mươi hai nghìn được hẳn hai cây dao tím hai đầu kèm bốn nắp đậy!",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 3, "options": [
                "Đi tới đâu sạch lông mày, lông tơ mặt với râu mép tới đó, êm ru không rát!",
                "Ba giây dọn sạch viền mày lẫn ria mép, có lưới bảo vệ không lo trầy da!",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Nhìn đống lông vụn gom sạch chỉ sau vài đường gạt nhẹ nè!",
                "Da láng mịn tức thì, ăn kem nền mướt rượt luôn!",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ mười bảy nghìn, hai cây ba mươi hai nghìn, bấm giỏ hàng chốt liền nhé!",
                "Giá hời mười bảy nghìn một cây, combo hai cây ba mươi hai nghìn ở giỏ hàng nha!",
            ]},
        ],
    },
    {
        "id": "fw02_reverse_proof_first",
        "archetype": "结果倒叙视觉冲击流 (开局先晒刮下毛茬)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Nhìn đống lông tơ với râu vụn trên tay em nè, tưởng mặt sạch mà cạo ra hết hồn luôn!",
                "Không cạo thì thôi, cạo nhẹ vài đường mà ra nguyên lớp lông măng đen kịt thế này đây!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Công thần chính là em dao cạo tím hai đầu có răng lưới bảo vệ siêu mịn này nha.",
                "Tất cả là nhờ cây dao hai đầu nhỏ gọn có lưới chống xước cực an toàn này đó.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "options": [
                "Đầu lớn dọn sạch lông má với trán, đầu nhỏ tỉa nét khung mày cực kỳ chuẩn xác.",
                "Nghiêng nhẹ bốn mươi lăm độ lướt êm trên da, người mới tập tỉa cũng không sợ lẹm.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, lấy hai cây chỉ ba mươi hai nghìn, bấm giỏ hàng màu cam ngay!",
                "Sắm liền combo hai cây ba mươi hai nghìn về xài dần, giỏ hàng ngay góc trái nhé!",
            ]},
        ],
    },
    {
        "id": "fw03_rapid_ugc_mashup",
        "archetype": "多博主快切证言流 (1秒1镜连切防审美疲劳)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "montage_cuts": 3, "options": [
                "Từ nam tới nữ ai dùng thử cây dao tím hai đầu này xong cũng mê tít vì cạo quá êm!",
                "Lý do nhà nhà đều đổi sang dùng dao cạo hai đầu màu tím nhám này thay cho dao cũ!",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 3, "options": [
                "Tỉa chân mày sắc nét, dọn lông tơ má, cạo râu cằm hay tỉa góc mũi đều gọn gàng trong một nốt nhạc.",
                "Cầm chắc tay, lưỡi bén vừa đủ kèm lưới chắn thông minh nên lướt nhanh vẫn cực kỳ êm da.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Mỗi đầu đều có nắp đậy trong suốt giữ vệ sinh sạch sẽ, bỏ túi mang đi đâu cũng tiện.",
                "Thiết kế hai đầu thông minh, mua một được hai đầu lưỡi chuyên biệt siêu bền.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ một cây mười bảy nghìn, hai cây ba mươi hai nghìn quá rẻ, đặt ngay ở giỏ hàng nhé!",
                "Chỉ mười bảy nghìn một cây, combo hai cây ba mươi hai nghìn, chốt liền kẻo hết nha!",
            ]},
        ],
    },
    {
        "id": "fw04_safety_palm_stress_test",
        "archetype": "硬核手心防刮实测流 (专打怕刮破皮痛点)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "prefer_keyword": "oldpain", "options": [
                "Sợ nhất là dùng lưỡi lam thường tỉa mày hơi lệch tay một xíu là xước đỏ rát cả mặt!",
                "Ai tay run hay bị dao cạo thường làm trầy da thì nhìn bài test thực tế này đi!",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "safetest", "options": [
                "Quẹt trực tiếp lên lòng bàn tay thế này mà vẫn êm ru nhờ lớp lưới bảo vệ dày khít.",
                "Đầu lưỡi có rãnh chắn an toàn li ti, miết nhẹ trên tay cũng không lo phạm vào da.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Một cây tích hợp sẵn đầu lớn cạo diện rộng và đầu nhỏ luồn lách tỉa đuôi mày nét căng.",
                "Thân nhựa nhám chống trượt tay, đi kèm nắp bảo vệ lưỡi cực kỳ chu đáo.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Giờ tự tỉa chân mày ở nhà vừa nhanh vừa đẹp, chẳng cần ra tiệm tốn kém nữa.",
                "Đưa nhẹ theo khung mày là gọn gàng sạch sẽ ngay trong ba mươi giây.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, combo hai cây ba mươi hai nghìn, bấm giỏ hàng bên dưới chốt ngay!",
            ]},
        ],
    },
    {
        "id": "fw05_makeup_cakey_rescue",
        "archetype": "底妆卡粉浮粉拯救流 (美妆人群精准种草)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "prefer_keyword": "fuzz", "options": [
                "Đánh nền hay bị mốc ở khóe mũi với hai bên má không phải do phấn dở đâu chị em ơi!",
                "Thủ phạm làm lớp kem nền không ăn da chính là lớp lông tơ li ti trên mặt đó.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "prefer_keyword": "fuzz", "options": [
                "Trước khi makeup chỉ cần lấy đầu bản to này đi nhẹ quanh má, trán và nhân trung một lượt.",
                "Lưỡi dao ôm sát bề mặt da, lấy đi lớp lông măng nhẹ nhàng mà không gây ửng đỏ.",
            ]},
            {"slot": "03_proof_result", "options": [
                "Cạo xong sờ lên da mướt mịn hẳn, tán kem nền tới đâu tiệp chặt vào da tới đó!",
                "Nhìn lớp lông tơ được dọn sạch là thấy da sáng hơn hẳn nửa tông rồi nè.",
            ]},
            {"slot": "04_product_closeup", "options": [
                "Còn đầu nhỏ ở dưới thì dùng định hình chân mày siêu tiện, một cây cân hết cả mặt.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây chỉ mười bảy nghìn, hai cây ba mươi hai nghìn, nhấn giỏ hàng màu cam săn ngay nha!",
            ]},
        ],
    },
    {
        "id": "fw06_couple_family_2pack",
        "archetype": "夫妻双支装场景分用流 (主推32K高客单Combo)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Mua luôn combo hai cây ba mươi hai nghìn chia cho hai vợ chồng dùng riêng cực kỳ vệ sinh!",
                "Đừng mua lẻ một cây, lấy combo hai cây ba mươi hai nghìn tính ra rẻ hơn mà tiện gấp đôi!",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Một cây vợ để bàn trang điểm tỉa chân mày với dọn lông mặt trước khi đi làm.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "stubble", "options": [
                "Cây còn lại chồng dùng tỉa râu mép, lông mai với những góc hẹp quanh cánh mũi gọn lẹ.",
            ]},
            {"slot": "03_proof_result", "options": [
                "Cả hai đầu đều có lưới bảo vệ an toàn và nắp đậy riêng biệt không lo lẫn lộn.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ mười bảy nghìn một cây, combo hai cây chỉ ba mươi hai nghìn ở giỏ hàng bên dưới nhé!",
            ]},
        ],
    },
    {
        "id": "fw07_male_precision_grooming",
        "archetype": "男声硬核理容专场流 (破圈男性受众蓝海)",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "02_action_demo", "prefer_keyword": "stubble", "options": [
                "Anh em nào hay có râu mọc lẻ tẻ quanh mép hay lông mày rậm giao nhau thì thử ngay cây này.",
                "Máy cạo râu to nhiều khi không tỉa sát được mép mũi với chân mày đâu anh em ạ.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Cây dao hai đầu này có một đầu mini chuyên trị mấy góc hẹp quanh mũi, tai và đuôi mày.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "prefer_keyword": "stubble", "options": [
                "Cạo khô trực tiếp luôn, đi tới đâu đứt gọn tới đó mà có răng bảo vệ không sợ xước mặt.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Gõ nhẹ ra tay nguyên đống râu vụn, nhìn gương thấy mặt mũi sáng sủa gọn gàng hẳn.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, làm luôn hai cây ba mươi hai nghìn để nhà một cây bỏ xe một cây nhé!",
            ]},
        ],
    },
    {
        "id": "fw08_2in1_anatomy_breakdown",
        "archetype": "大小双头结构拆解测评流 (理性功能党转化)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Tại sao thiết kế dao cạo hai đầu to nhỏ thế này lại tiện hơn hẳn dao một đầu truyền thống?",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "fuzz", "options": [
                "Đầu lớn dài giúp đi nhanh vùng trán, má và cổ chỉ trong vài đường lướt nhẹ.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Còn đầu nhỏ xíu ở đầu kia giúp căn chỉnh đỉnh mày, hốc mắt cực chuẩn không lo cạo lố vào lông mày chính.",
            ]},
            {"slot": "03_proof_result", "options": [
                "Dùng xong lau nhẹ đậy nắp trong suốt lại là sạch bóng, nhỏ như cây bút mang đi đâu cũng gọn.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Giá chỉ mười bảy nghìn một cây, combo hai cây ba mươi hai nghìn, bấm giỏ hàng đặt liền nha!",
            ]},
        ],
    },
    {
        "id": "fw09_price_anchor_milk_tea",
        "archetype": "半杯奶茶钱价格锚点流 (下沉市场高CTR)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "options": [
                "Ra tiệm tỉa chân mày một lần đã mấy chục nghìn, trong khi chưa tới nửa ly trà sữa đã mua được em này!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Mười bảy nghìn một cây, ba mươi hai nghìn được hẳn hai cây dao hai đầu tím nhám kèm bốn nắp chắn bụi.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 3, "options": [
                "Ở nhà lúc nào rảnh lôi ra tỉa chân mày, cạo ria mép, dọn lông tay lông mặt êm ru sạch bong.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Rẻ mà dùng bền cả năm trời, bấm ngay giỏ hàng màu cam bên dưới chốt đơn nhé!",
            ]},
        ],
    },
    {
        "id": "fw10_beginner_3step_tutorial",
        "archetype": "手残党三步保姆级修眉流 (高收藏高完播教学)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "options": [
                "Mới tập tỉa chân mày sợ nhất là trượt tay bay mất nửa hàng mày thì làm theo ba bước này nha!",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "fuzz", "options": [
                "Bước một, dùng đầu lớn đi nhẹ phần lông tơ phía trên trán xuống sát khung mày trên.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Bước hai, xoay sang đầu nhỏ tỉa gọn phần lông thừa dưới bầu mắt và phần giao giữa hai đầu mày.",
            ]},
            {"slot": "03_proof_result", "options": [
                "Nhờ có răng lưới bảo vệ nên đi sát da vẫn êm, khung mày hiện ra gọn nét tự nhiên liền!",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, hai cây ba mươi hai nghìn cho người mới tập, đặt ngay trong giỏ hàng nha!",
            ]},
        ],
    },
    {
        "id": "fw11_closeup_satisfying_shave",
        "archetype": "超近景沉浸刮毛解压流 (强停留完播钩子)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "montage_cuts": 2, "options": [
                "Xem cận cảnh đường dao lướt tới đâu gom sạch lớp lông rậm tới đó nhìn đã con mắt thật sự!",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Lông đứt gọn ngay sát gốc mà bề mặt da vẫn phẳng mịn, không hề thấy vết hằn đỏ.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Lưỡi thép sắc mịn kết hợp rãnh lưới an toàn trên cả hai đầu lớn nhỏ cực kỳ thông minh.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Trải nghiệm thử một cây chỉ mười bảy nghìn, hai cây ba mươi hai nghìn tại giỏ hàng bên dưới nhé!",
            ]},
        ],
    },
    {
        "id": "fw12_portable_bag_essential",
        "archetype": "随身化妆包救急神器流 (通勤旅行场景切入)",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Nhỏ gọn đúng bằng cây bút kẻ mày mà cứu nguy biết bao nhiêu lần trước khi đi hẹn hay chụp ảnh!",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "options": [
                "Ra nắng mới phát hiện ria mép hay đuôi mày mọc lởm chởm, rút trong túi ra quẹt khô vài đường là sạch đẹp.",
            ]},
            {"slot": "03_proof_result", "options": [
                "Có sẵn hai nắp đậy kín hai đầu nên quăng vào túi xách hay balo du lịch hoàn toàn yên tâm.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ mười bảy nghìn một cây, mua combo hai cây ba mươi hai nghìn để sẵn trong túi ngay nha!",
            ]},
        ],
    },
]


def load_all_frameworks(sku_dir: Path, profile: dict) -> list[dict]:
    """Combine built-in multi-archetype frameworks + SKU shot_templates + AI-cloned viral_frameworks.json."""
    out: list[dict] = []
    seen_ids: set[str] = set()

    # 1. Include 12 diverse built-in frameworks if SKU is eyebrow/facial razor, else convert shot_templates
    is_razor = "dao cạo" in profile.get("product_name_vi", "").lower() or "修眉刀" in profile.get("product_name_zh", "")
    if is_razor:
        for fw in BUILTIN_EYEBROW_FRAMEWORKS:
            out.append(fw)
            seen_ids.add(fw["id"])

    # 2. Include SKU's own shot_templates
    for tpl in profile.get("shot_templates", []):
        tid = tpl.get("id", f"tpl_{len(out)+1}")
        if tid not in seen_ids:
            out.append({
                "id": tid,
                "archetype": tpl.get("name", tid),
                "voice": tpl.get("voice"),
                "beats": [{"slot": b["slot"], "prefer_keyword": b.get("prefer_keyword"), "options": [b["text"]]} for b in tpl.get("beats", [])],
            })
            seen_ids.add(tid)

    # 3. Include AI-cloned viral frameworks extracted from top-selling FastMoss videos!
    vf_path = sku_dir / "viral_frameworks.json"
    if vf_path.exists():
        try:
            cloned = json.loads(vf_path.read_text(encoding="utf-8"))
            for fw in cloned:
                fid = fw.get("id", "")
                if fid and fid not in seen_ids and fw.get("beats"):
                    out.append(fw)
                    seen_ids.add(fid)
        except Exception:
            pass

    return out


def instantiate_framework(fw: dict, profile: dict, rng: random.Random) -> dict:
    """Instantiate one concrete script & beat plan (including montage_cuts & prefer_keyword) from a framework."""
    beats = []
    for b in fw["beats"]:
        opts = b.get("options") or ([b["text"]] if b.get("text") else [""])
        picked_txt = rng.choice(opts)
        beats.append({
            "slot": b["slot"],
            "text": picked_txt,
            "prefer_keyword": b.get("prefer_keyword"),
            "montage_cuts": int(b.get("montage_cuts", 1)),
        })
    voices = profile.get("voices") or ["vi-VN-HoaiMyNeural"]
    voice = fw.get("voice") if (fw.get("voice") and rng.random() < 0.75) else rng.choice(voices)
    return {
        "id": fw["id"],
        "archetype": fw.get("archetype", fw["id"]),
        "voice": voice,
        "rate": "+11%",
        "beats": beats,
    }
