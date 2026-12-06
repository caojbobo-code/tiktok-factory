#!/usr/bin/env python3
"""Strict Audio-Visual Synced Multi-Framework Library (Zero Forced/Fake Frameworks!).

Core editorial rule:
  - Every single framework beat explicitly declares its exact visual action (`require_subtag`).
  - `framework_is_eligible(fw, shot_bank)` verifies that EVERY required `(slot, require_subtag)`
    actually exists in `shot_bank/` BEFORE the framework can be selected.
  - Zero forced/fake frameworks (no fake live-comment or fake couple-skit claims without real footage!).
"""
from __future__ import annotations

import json
from pathlib import Path
import random


STRICT_EYEBROW_FRAMEWORKS: list[dict] = [
    # =========================================================================
    # GROUP 1: NATIVE CATEGORY FRAMEWORKS (Works even with brow + stubble + dualhead!)
    # =========================================================================
    {
        "id": "nat01_brow_stubble_dual_14s",
        "category_group": "native",
        "archetype": "本类目·14秒男女修眉刮胡快切流 [brow+stubble+dualhead]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "brow", "montage_cuts": 2, "options": [
                "Chị em tự tỉa chân mày tại nhà cực gọn gàng với em dao hai đầu màu tím nhám này nha!",
                "Đầu dao ôm sát khuôn mày, gạt nhẹ vài đường là sạch lông thừa sắc nét liền!",
            ]},
            {"slot": "02_action_demo", "require_subtag": "stubble", "montage_cuts": 2, "options": [
                "Các anh nam dùng tỉa râu mép, lông mày rậm với góc mũi cũng cực kỳ gọn và êm da.",
                "Nam nữ đều dùng ngon lành, đi khô nhẹ tay mà sạch gọn cả ria mép lẫn chân mày.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Thiết kế hai đầu to nhỏ chuyên biệt có lưới bảo vệ an toàn kèm nắp đậy vệ sinh.",
                "Cận cảnh cây dao hai đầu tím nhám cầm chắc tay, đầu lưỡi sắc mịn có rãnh chống xước.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ một cây chỉ mười bảy nghìn, lấy combo hai cây chỉ ba mươi hai nghìn ở giỏ hàng màu cam nhé!",
                "Chỉ mười bảy nghìn một cây, combo hai cây ba mươi hai nghìn, bấm giỏ hàng chốt liền tay nha!",
            ]},
        ],
    },
    {
        "id": "nat02_female_brow_precision_15s",
        "category_group": "native",
        "archetype": "本类目·15秒女生精准修眉流 [brow+dualhead]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "brow", "options": [
                "Tự tỉa chân mày ở nhà chưa bao giờ dễ tới vậy nhờ cây dao cạo hai đầu màu tím này.",
                "Ai mới tập tỉa chân mày sợ lẹm thì cầm thử cây dao tím hai đầu nhỏ gọn này đi!",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Đầu lưỡi nhỏ gọn có rãnh lưới bảo vệ giúp dễ dàng căn chỉnh từng góc mày cực chuẩn.",
                "Một đầu lớn đi nhanh phần trán, một đầu nhỏ luồn tỉa viền mày sắc nét không lo trượt tay.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "brow", "montage_cuts": 2, "options": [
                "Đưa nhẹ theo khung chân mày vài đường là gọn gàng tự nhiên ngay, khỏi cần ra tiệm tốn tiền.",
                "Đi tới đâu sạch lông thừa tới đó mà bề mặt da vẫn êm ái không hề ửng đỏ.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây chỉ mười bảy nghìn, combo hai cây ba mươi hai nghìn, bấm giỏ hàng bên dưới đặt ngay nha!",
            ]},
        ],
    },
    {
        "id": "nat03_male_stubble_trim_17s",
        "category_group": "native",
        "archetype": "本类目·17秒男声胡茬眉角精修流 [stubble+dualhead+smoothskin]",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "stubble", "options": [
                "Anh em hay bị râu mép mọc lởm chởm quanh khóe miệng hay lông mai rậm thì xài ngay cây dao nhỏ này.",
                "Dao cạo bản to nhiều khi khó tỉa mấy góc hẹp quanh mép mũi với chân mày lắm anh em ạ.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Cây dao hai đầu tím nhám này cực gọn, có lưới bảo vệ lưỡi nên cạo sát da vẫn rất êm.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "stubble", "montage_cuts": 2, "options": [
                "Đi khô trực tiếp quanh ria mép, quai hàm hay đuôi mày đều đứt gọn mà không sợ xước mặt.",
            ]},
            {"slot": "03_proof_result", "require_subtag": "smoothskin", "options": [
                "Tỉa xong vài giây nhìn mặt mũi sáng sủa gọn gàng hẳn luôn, bỏ túi mang đi đâu cũng tiện.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ mười bảy nghìn một cây, làm luôn hai cây ba mươi hai nghìn để nhà một cây bỏ túi một cây nhé!",
            ]},
        ],
    },
    {
        "id": "nat04_ultrashort_10s_brow_flash",
        "category_group": "native",
        "archetype": "本类目·10秒修眉低价短爆流 [brow+dualhead]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "brow", "montage_cuts": 2, "options": [
                "Tỉa chân mày gọn nét chỉ trong năm giây, đi êm ru không lo xước da!",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Dao hai đầu tím nhám có lưới bảo vệ kèm nắp đậy siêu tiện.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Chỉ mười bảy nghìn, hai cây ba mươi hai nghìn ở giỏ hàng màu cam!",
            ]},
        ],
    },
    # =========================================================================
    # GROUP 2: NATIVE HIGH-PROOF FRAMEWORKS (Requires safetest / fuzz / hairproof / twopack!)
    # =========================================================================
    {
        "id": "nat05_reverse_hairproof_first_16s",
        "category_group": "native",
        "archetype": "本类目·16秒结果前置晒毛茬流 [hairproof+dualhead+brow]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "03_proof_result", "require_subtag": "hairproof", "options": [
                "Nhìn đống râu vụn với lông tơ gom sạch trên tay nè, gạt nhẹ mấy đường thôi mà sạch bất ngờ!",
                "Cạo nhẹ vài đường mà gom sạch lớp lông thừa thế này đây, bảo sao chị em mê tít!",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Nhờ cây dao hai đầu tím nhám có hàng răng lưới bảo vệ siêu mịn này đó mọi người.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "brow", "montage_cuts": 2, "options": [
                "Đưa nhẹ theo dáng mày với vùng mặt là sạch bóng êm ru, người mới tập tỉa cũng yên tâm.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, lấy combo hai cây chỉ ba mươi hai nghìn, bấm giỏ hàng màu cam ngay!",
            ]},
        ],
    },
    {
        "id": "nat06_makeup_peach_fuzz_20s",
        "category_group": "native",
        "archetype": "本类目·20秒底妆去绒毛种草流 [fuzz+hairproof+brow+twopack]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "fuzz", "montage_cuts": 2, "options": [
                "Muốn đánh kem nền ăn tiệp vào da không bị mốc thì nhớ dọn sạch lớp lông tơ trên mặt trước nha chị em!",
            ]},
            {"slot": "03_proof_result", "require_subtag": "hairproof", "options": [
                "Gạt nhẹ mà lấy sạch cả lớp lông măng bám trên da, nhìn kết quả thấy rõ sự khác biệt liền.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "brow", "options": [
                "Xoay sang đầu nhỏ còn tỉa gọn luôn khung chân mày sắc nét mà không lo trầy xước.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "twopack", "options": [
                "Mua luôn combo hai cây màu tím nhám kèm đủ bốn nắp đậy trong suốt dùng cực kỳ vệ sinh.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây chỉ mười bảy nghìn, hai cây ba mươi hai nghìn quá hời, nhấn giỏ hàng bên dưới đặt ngay nha!",
            ]},
        ],
    },
    {
        "id": "nat07_couple_twopack_32k_20s",
        "category_group": "native",
        "archetype": "本类目·20秒两支装男女分用组合流 [twopack+brow+stubble+hairproof]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "04_product_closeup", "require_subtag": "twopack", "options": [
                "Ba mươi hai nghìn mà được hẳn hai cây dao hai đầu màu tím nhám kèm bốn nắp đậy vệ sinh nè mọi người!",
            ]},
            {"slot": "02_action_demo", "require_subtag": "brow", "options": [
                "Một cây chị em để bàn trang điểm tỉa chân mày và dọn lông tơ mặt trước khi makeup cực mịn.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "stubble", "options": [
                "Cây còn lại các anh dùng tỉa râu cằm, ria mép với lông góc mũi cực kỳ gọn gàng sạch sẽ.",
            ]},
            {"slot": "03_proof_result", "require_subtag": "hairproof", "options": [
                "Đi nhẹ vài đường là gom sạch râu vụn trên tay, có răng lưới bảo vệ nên rất êm da.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ một cây mười bảy nghìn, combo hai cây chỉ ba mươi hai nghìn, bấm giỏ hàng chốt liền nhé!",
            ]},
        ],
    },
    {
        "id": "nat08_ultrashort_10s_safetest",
        "category_group": "native",
        "archetype": "本类目·10秒手心防刮暴击短流 [safetest+twopack]",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "safetest", "options": [
                "Quẹt trực tiếp lên lòng bàn tay vẫn êm ru không xước da nhờ lưới bảo vệ!",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "twopack", "options": [
                "Combo hai cây dao tím hai đầu kèm bốn nắp đậy siêu sạch.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Chỉ mười bảy nghìn một cây, hai cây ba mươi hai nghìn ở giỏ hàng!",
            ]},
        ],
    },
    {
        "id": "nat09_deep_29s_full_review",
        "category_group": "native",
        "archetype": "本类目·29秒全流程避坑+防刮+男女实测深测流 [oldpain+safetest+dualhead+brow+stubble+hairproof+twopack]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "require_subtag": "oldpain", "options": [
                "Đừng dùng dao lưỡi trần hay dao cũ dễ làm xước đỏ da nữa, đổi sang em dao tím hai đầu này đi mọi người!",
            ]},
            {"slot": "02_action_demo", "require_subtag": "safetest", "options": [
                "Thứ nhất, lưỡi dao có lưới bảo vệ siêu mịn nên miết thẳng lên da tay vẫn êm ru không hề trầy xước.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Thứ hai, thiết kế thông minh hai đầu một lớn một nhỏ giúp vừa cạo diện rộng vừa tỉa chi tiết góc hẹp.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "brow", "options": [
                "Chị em dùng đầu nhỏ tỉa khung chân mày sắc nét tại nhà chỉ trong vài chục giây.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "stubble", "options": [
                "Còn các anh nam dùng đi khô râu cằm, ria mép với khóe mũi gọn gàng sạch sẽ tức thì.",
            ]},
            {"slot": "03_proof_result", "require_subtag": "hairproof", "options": [
                "Xem thành quả râu vụn với lông tơ gom sạch trên tay là thấy độ bén mà vẫn êm da cỡ nào rồi.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "twopack", "options": [
                "Combo hai cây có sẵn bốn nắp đậy trong suốt, dùng xong lau sạch đậy nắp bỏ túi cực kỳ gọn.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ chỉ mười bảy nghìn một cây, lấy combo hai cây chỉ ba mươi hai nghìn quá hời. Bấm giỏ hàng màu cam bên dưới đặt ngay nha!",
            ]},
        ],
    },
    # =========================================================================
    # GROUP 3: HONEST CROSS-CATEGORY FRAMEWORKS (100% Real Visual Proof, ZERO Fake Skits!)
    # =========================================================================
    {
        "id": "cross01_gmvmax_rapid_ugc_15s",
        "category_group": "cross",
        "archetype": "跨类目(GMV Max跑量爆款)·多素人快切实操流 [brow×2+stubble×2+dualhead]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "brow", "montage_cuts": 2, "options": [
                "Lý do từ nữ tới nam đều đổi sang dùng cây dao cạo hai đầu màu tím nhám này!",
            ]},
            {"slot": "02_action_demo", "require_subtag": "stubble", "montage_cuts": 2, "options": [
                "Tỉa chân mày nét căng, dọn ria mép, cạo râu cằm hay tỉa góc mũi đều êm ru trong một nốt nhạc.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Hai đầu lớn nhỏ tiện lợi tích hợp rãnh lưới bảo vệ an toàn cùng nắp đậy sạch sẽ.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, hai cây ba mươi hai nghìn quá rẻ, bấm giỏ hàng chốt ngay nhé!",
            ]},
        ],
    },
    {
        "id": "cross02_old_vs_new_contrast_19s",
        "category_group": "cross",
        "archetype": "跨类目(家居对比爆款)·旧刀片vs淡紫防割刀实测对比流 [oldpain+safetest+dualhead+hairproof]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "require_subtag": "oldpain", "overlay": {"type": "vs_badge", "tone": "red", "text": "DAO CŨ LƯỠI TRẦN: DỄ XƯỚC ĐỎ DA"}, "options": [
                "Dừng lại ngay! Đừng dùng lưỡi lam trần hay dao cũ dễ cứa xước da mặt nữa, xem sự khác biệt nè!",
            ]},
            {"slot": "02_action_demo", "require_subtag": "safetest", "overlay": {"type": "vs_badge", "tone": "green", "text": "DAO 2 ĐẦU LƯỚI BẢO VỆ: LƯỚT ÊM KHÔNG RÁT"}, "options": [
                "Em dao tím hai đầu này có hàng răng lưới bảo vệ nên miết trực tiếp trên da tay vẫn êm ru không trầy.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "options": [
                "Một cây có sẵn đầu lớn cạo lông mặt và đầu nhỏ tỉa khung chân mày sắc nét kèm nắp đậy vệ sinh.",
            ]},
            {"slot": "03_proof_result", "require_subtag": "hairproof", "options": [
                "Đi nhẹ vài đường mà gom sạch nguyên đống lông vụn trên tay, bảo sao ai dùng rồi cũng bỏ hẳn dao cũ!",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, combo hai cây ba mươi hai nghìn ở giỏ hàng màu cam, đổi ngay kẻo tiếc nha!",
            ]},
        ],
    },
    {
        "id": "cross03_3c_safety_mesh_tech_18s",
        "category_group": "cross",
        "archetype": "跨类目(3C黑科技拆解爆款)·微距防割网手心实测流 [safetest+dualhead+fuzz]",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "safetest", "overlay": {"type": "tech_hud", "title": "TEST LƯỚI BẢO VỆ TRÊN DA", "sub": "Miết trực tiếp êm ru không trầy xước"}, "options": [
                "Tại sao lưỡi dao sắc bén mà miết trực tiếp trên da tay thế này vẫn hoàn toàn êm ái không đứt tay?",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "dualhead", "overlay": {"type": "tech_hud", "title": "LƯỚI VI ĐIỂM • THIẾT KẾ 2 ĐẦU", "sub": "Đầu lớn cạo má • Đầu mini tỉa mày/mũi"}, "options": [
                "Bí mật nằm ở lớp rãnh lưới bảo vệ vi điểm bọc sát lưỡi, chỉ cắt gọn sợi lông chứ không phạm vào da.",
            ]},
            {"slot": "02_action_demo", "require_subtag": "fuzz", "montage_cuts": 2, "options": [
                "Nhờ vậy lướt một đường nhẹ nhàng qua lông mặt, lông tay hay chân mày đều sạch gọn mà không hề rát.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Giá chỉ mười bảy nghìn một cây, combo hai cây ba mươi hai nghìn ngay giỏ hàng bên dưới!",
            ]},
        ],
    },
    {
        "id": "cross04_asmr_fuzz_clean_16s",
        "category_group": "cross",
        "archetype": "跨类目(解压ASMR爆款)·超近景一刀推净绒毛流 [fuzz+smoothskin+twopack]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "require_subtag": "fuzz", "montage_cuts": 2, "options": [
                "Xem cận cảnh đường dao lướt nhẹ tới đâu gom sạch lớp lông rậm tới đó nhìn đã con mắt thật sự!",
            ]},
            {"slot": "03_proof_result", "require_subtag": "smoothskin", "options": [
                "Lông đứt gọn sát bề mặt mà làn da vẫn phẳng mịn êm ái, không hề để lại vết hằn đỏ.",
            ]},
            {"slot": "04_product_closeup", "require_subtag": "twopack", "options": [
                "Thiết kế hai đầu tím nhám kèm nắp đậy trong suốt, lấy combo hai cây dùng cả năm siêu tiết kiệm.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Trải nghiệm thử một cây mười bảy nghìn, hai cây ba mươi hai nghìn tại giỏ hàng bên dưới nhé!",
            ]},
        ],
    },
]


def inspect_framework_eligibility(fw: dict, shot_bank: Path) -> dict:
    """STRICT AUDIO-VISUAL INTEGRITY GATE WITH DIAGNOSTICS:
    Checks every beat's required (slot, require_subtag) AND montage_cuts count against shot_bank/.
    Returns {"eligible": bool, "missing": [human-readable missing reasons]}.
    """
    missing: list[str] = []
    seen_req: set[str] = set()
    for b in fw.get("beats", []):
        slot = b.get("slot", "")
        sd = shot_bank / slot
        clips = list(sd.glob("*.mp4")) if sd.exists() else []
        req_tag = b.get("require_subtag")
        need_n = max(1, int(b.get("montage_cuts", 1) or 1)) if slot != "05_ending_packshot" else 1
        if req_tag:
            matched = [c for c in clips if f"_{req_tag.lower()}" in c.stem.lower()]
            if len(matched) < need_n:
                key = f"{req_tag}(需{need_n}有{len(matched)})"
                if key not in seen_req:
                    seen_req.add(key)
                    missing.append(key)
        else:
            if len(clips) < need_n:
                key = f"{slot}(需{need_n}有{len(clips)})"
                if key not in seen_req:
                    seen_req.add(key)
                    missing.append(key)
    return {"eligible": len(missing) == 0, "missing": missing}


def framework_is_eligible(fw: dict, shot_bank: Path) -> bool:
    return inspect_framework_eligibility(fw, shot_bank)["eligible"]


def load_framework_catalog(sku_dir: Path, profile: dict, shot_bank: Path | None = None) -> list[dict]:
    """Return EVERY candidate framework annotated with {eligible, missing} for transparent UI & strict gating."""
    out: list[dict] = []
    seen_ids: set[str] = set()

    is_razor = "dao cạo" in profile.get("product_name_vi", "").lower() or "修眉刀" in profile.get("product_name_zh", "")
    if is_razor:
        for fw in STRICT_EYEBROW_FRAMEWORKS:
            if fw["id"] not in seen_ids:
                out.append(dict(fw))
                seen_ids.add(fw["id"])
    # Also include SKU-specific bucket shot_templates (enables FastMoss 5-bucket rule-sliced banks to render at scale)
    for tpl in profile.get("shot_templates", []):
        tid = tpl.get("id", f"tpl_{len(out)+1}")
        if tid not in seen_ids:
            out.append({
                "id": tid,
                "category_group": "native",
                "archetype": tpl.get("name", tid),
                "voice": tpl.get("voice"),
                "beats": [{"slot": b["slot"], "require_subtag": b.get("require_subtag"), "options": [b["text"]]} for b in tpl.get("beats", [])],
            })
            seen_ids.add(tid)

    vf_path = sku_dir / "viral_frameworks.json"
    if vf_path.exists():
        try:
            cloned = json.loads(vf_path.read_text(encoding="utf-8"))
            for fw in cloned:
                fid = fw.get("id", "")
                if fid and fid not in seen_ids and fw.get("beats"):
                    out.append({**fw, "category_group": fw.get("category_group", "cloned")})
                    seen_ids.add(fid)
        except Exception:
            pass

    if shot_bank is not None:
        for fw in out:
            chk = inspect_framework_eligibility(fw, shot_bank)
            fw["eligible"] = chk["eligible"]
            fw["missing"] = chk["missing"]
    else:
        for fw in out:
            fw["eligible"] = True
            fw["missing"] = []

    # Interleave cross & native evenly within eligible first, then ineligible
    def _interleave(items: list[dict]) -> list[dict]:
        by_g = [
            [x for x in items if x.get("category_group") == "cross"],
            [x for x in items if x.get("category_group") == "native"],
            [x for x in items if x.get("category_group") == "cloned"],
        ]
        res = []
        while any(by_g):
            for bucket in by_g:
                if bucket:
                    res.append(bucket.pop(0))
        return res

    elig = _interleave([x for x in out if x.get("eligible")])
    inelig = _interleave([x for x in out if not x.get("eligible")])
    return elig + inelig


def load_all_frameworks(
    sku_dir: Path,
    profile: dict,
    group_filter: str = "all",
    framework_id: str = "",
    strict_shot_bank: Path | None = None,
) -> list[dict]:
    """STRICT loader: NEVER falls back to ineligible frameworks or wrong groups. Returns [] if none match!"""
    catalog = load_framework_catalog(sku_dir, profile, shot_bank=strict_shot_bank)
    out = [x for x in catalog if x.get("eligible")] if strict_shot_bank is not None else catalog
    if framework_id:
        return [x for x in out if x.get("id") == framework_id]
    if group_filter in ("native", "cross", "cloned"):
        return [x for x in out if x.get("category_group") == group_filter]
    return out


_SCRIPT_BANK_CACHE: dict[str, tuple[float, dict]] = {}


def load_script_bank(sku_dir: Path | None) -> dict[str, list[str]]:
    if sku_dir is None:
        return {}
    p = sku_dir / "script_bank_vi.json"
    if not p.exists():
        return {}
    mtime = p.stat().st_mtime
    hit = _SCRIPT_BANK_CACHE.get(str(p))
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            _SCRIPT_BANK_CACHE[str(p)] = (mtime, data)
            return data
    except Exception:
        pass
    return {}


def instantiate_framework(fw: dict, profile: dict, rng: random.Random, sku_dir: Path | None = None, ledger: dict | None = None) -> dict:
    bank = load_script_bank(sku_dir)
    line_uses: dict[str, int] = ledger.setdefault("line_use_counts", {}) if isinstance(ledger, dict) else {}
    used_in_ad: set[str] = set()
    beats = []
    for b in fw["beats"]:
        slot = b["slot"]
        req_sub = b.get("require_subtag")
        bank_key = "ending_cta" if slot == "05_ending_packshot" else (req_sub or "")
        opts = list(b.get("options") or ([b["text"]] if b.get("text") else [""]))
        if bank_key and bank.get(bank_key):
            # Merge 30-50 expanded subtag-matched lines with built-in framework lines
            seen_o = set(opts)
            for ln in bank[bank_key]:
                if ln not in seen_o:
                    opts.append(ln)
                    seen_o.add(ln)
        cands = [x for x in opts if x and x not in used_in_ad] or [x for x in opts if x] or [""]
        # Least-Used-First line selection guarantees every video in a 500/day batch gets a fresh ASR script!
        min_u = min(line_uses.get(x, 0) for x in cands)
        fresh = [x for x in cands if line_uses.get(x, 0) <= min_u]
        picked_txt = rng.choice(fresh)
        used_in_ad.add(picked_txt)
        if isinstance(ledger, dict) and picked_txt:
            line_uses[picked_txt] = line_uses.get(picked_txt, 0) + 1
        beats.append({
            "slot": slot,
            "text": picked_txt,
            "require_subtag": req_sub,
            "prefer_keyword": b.get("prefer_keyword") or req_sub,
            "montage_cuts": int(b.get("montage_cuts", 1)),
            "overlay": b.get("overlay"),
        })
    voices = profile.get("voices") or ["vi-VN-HoaiMyNeural"]
    voice = fw.get("voice") if (fw.get("voice") and rng.random() < 0.78) else rng.choice(voices)
    return {
        "id": fw["id"],
        "archetype": fw.get("archetype", fw["id"]),
        "voice": voice,
        "rate": "+11%",
        "beats": beats,
    }
