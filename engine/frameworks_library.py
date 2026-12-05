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
            {"slot": "01_hook_pain", "overlay": {"type": "vs_badge", "tone": "red", "text": "RA TIỆM TỈA MÀY: 50.000₫ / LẦN"}, "options": [
                "Ra tiệm tỉa chân mày một lần đã mấy chục nghìn, trong khi chưa tới nửa ly trà sữa đã mua được em này!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "overlay": {"type": "vs_badge", "tone": "green", "text": "TỰ LÀM Ở NHÀ: 17.000₫ • 2 CÂY 32.000₫"}, "options": [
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
    # === ULTRA-SHORT 8-11s HIGH-COMPLETION VIRAL FLASH TIER (3 BEATS) ===
    {
        "id": "fw13_ultrashort_9s_hook",
        "archetype": "9秒极速痛点直给流 (高完播冲动单)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "montage_cuts": 2, "options": [
                "Cạo sạch chân mày với lông mặt chỉ ba giây, êm ru không rát da!",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Nhìn đống lông vụn sạch bong nhờ lưỡi lưới bảo vệ nè!",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Chỉ mười bảy nghìn, hai cây ba mươi hai nghìn ở giỏ hàng!",
            ]},
        ],
    },
    {
        "id": "fw14_ultrashort_10s_palm_test",
        "archetype": "10秒手心防刮暴击流 (强信任极速转化)",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "02_action_demo", "prefer_keyword": "safetest", "options": [
                "Miết thẳng lên lòng bàn tay vẫn không xước da nhờ lưới bảo vệ!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Dao hai đầu lớn nhỏ tím nhám kèm nắp đậy siêu sạch.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ mười bảy nghìn, combo hai cây ba mươi hai nghìn chốt liền!",
            ]},
        ],
    },
    {
        "id": "fw15_ultrashort_10s_price_shock",
        "archetype": "10秒17K低价闪切流 (GMV Max跑量神器)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Ba mươi hai nghìn hai cây dao tím hai đầu kèm bốn nắp đậy!",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 3, "options": [
                "Tỉa mày, cạo ria mép, dọn lông tơ mặt cực gọn trong tích tắc!",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Nhấn giỏ hàng màu cam bên dưới săn giá hời ngay nha!",
            ]},
        ],
    },
    # === DEEP REVIEW 26-36s HIGH-WATCH-TIME TIER (7-8 BEATS) ===
    {
        "id": "fw16_deep_28s_qa_objections",
        "archetype": "28秒买家3大顾虑答疑测评流 (高停留强拔草)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "prefer_keyword": "oldpain", "options": [
                "Nhiều bạn hỏi em dùng dao cạo lông mặt có bị xước đỏ hay làm lông mọc cứng hơn không, nay em giải đáp hết luôn nha!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Thứ nhất, cây dao tím hai đầu này không phải lưỡi trần bình thường mà có hàng răng lưới bảo vệ siêu mịn.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "safetest", "options": [
                "Quẹt trực tiếp trên da tay hay da mặt đều lướt êm ru, người mới tập tỉa chân mày lần đầu cũng cực kỳ yên tâm.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "fuzz", "options": [
                "Thứ hai, khi nghiêng nhẹ bốn mươi lăm độ đi xuôi chiều lông, lưỡi dao chỉ cắt gọn phần ngọn lông tơ sát bề mặt.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Nhìn lớp lông măng gom sạch trên tay nè, cạo xong thoa dưỡng ẩm hay đánh kem nền tiệp da mịn màng thấy rõ.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Thứ ba, cây dao có tận hai đầu lớn nhỏ tiện lợi, đầu lớn cạo má trán còn đầu nhỏ định hình đuôi mày với cánh mũi.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây chỉ mười bảy nghìn, lấy combo hai cây chỉ ba mươi hai nghìn có đủ bốn nắp đậy vệ sinh. Bấm giỏ hàng màu cam bên dưới đặt ngay nha!",
            ]},
        ],
    },
    {
        "id": "fw17_deep_32s_fullface_5zones",
        "archetype": "32秒全脸5大部位实操深测流 (男女通吃高转化)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Chỉ một cây dao cạo tím hai đầu nhỏ xíu thế này thôi mà dọn sạch được tận năm vùng lông thừa trên gương mặt đó mọi người!",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Vùng một là khung chân mày: dùng đầu nhỏ tỉa sạch lông lởm chởm dưới bầu mắt mà không sợ lẹm vào dáng mày chính.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "fuzz", "options": [
                "Vùng hai là lông tơ hai bên má với trán: xoay sang đầu bản to lướt nhẹ giúp da sáng hẳn và đánh nền không còn bị mốc.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "stubble", "options": [
                "Vùng ba là ria mép với râu cằm: cả nam lẫn nữ đều tỉa gọn gàng trong vài giây mà không cần bọt cạo cầu kỳ.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "options": [
                "Vùng bốn và năm là mấy góc hẹp quanh cánh mũi và vành tai mà dao cạo bản to bình thường không thể luồn vào được.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Xem thành quả rớt ra tay nè, gọn gàng sạch sẽ mà da vẫn êm ái nhờ lớp lưới chắn bảo vệ an toàn.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Dùng xong chỉ cần lau sạch rồi đậy hai nắp trong suốt lại, bỏ túi xách mang đi làm hay du lịch cực kỳ vệ sinh.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ chỉ mười bảy nghìn một cây, mua combo hai cây ba mươi hai nghìn xài cả nhà quá hời. Chốt đơn trong giỏ hàng góc trái ngay nha!",
            ]},
        ],
    },
    {
        "id": "fw18_deep_30s_male_unboxing_vs_shaver",
        "archetype": "30秒男声开箱对比电动剃须刀流 (高客单家庭装)",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "01_hook_pain", "options": [
                "Anh em dùng máy cạo râu điện xịn mấy triệu nhiều khi vẫn bó tay với mấy sợi râu mép lẻ tẻ hay lông mày rậm đúng không?",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Đây là lý do mình thủ sẵn hai cây dao cạo hai đầu màu tím nhám này, nhỏ gọn bằng cây bút nhưng giải quyết triệt để mọi góc chết.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "stubble", "options": [
                "Đầu nhỏ thiết kế chuẩn xác giúp tỉa gọn phần giao giữa hai đầu mày, khóe mũi với râu cằm cực kỳ sắc nét.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "options": [
                "Đầu lớn thì đi nhanh phần lông mai với râu quai nón, cạo khô trực tiếp vẫn lướt ngọt mà không lo trầy xước nhờ lưới bảo vệ.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Gạt nhẹ mấy đường râu vụn rớt đầy tay, mặt mũi nhìn sáng sủa chỉn chu hẳn trước khi ra ngoài gặp khách.",
            ]},
            {"slot": "04_product_closeup", "options": [
                "Mỗi đầu đều có nắp chắn bụi trong suốt, bỏ cốp xe hay balo đi công tác đều gọn gàng sạch sẽ.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây có mười bảy nghìn, lấy luôn combo hai cây ba mươi hai nghìn chia vợ một cây chồng một cây. Bấm giỏ hàng bên dưới đặt ngay anh em nhé!",
            ]},
        ],
    },
    # === LONG-FORM 42-50s MASTERCLASS / ORGANIC TRAFFIC POOL TIER (10 BEATS) ===
    {
        "id": "fw19_long_44s_complete_masterclass",
        "archetype": "44秒长视频保姆级对比+实测+囤货全攻略 (自然流长视频池)",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "prefer_keyword": "oldpain", "options": [
                "Trước đây mỗi lần tự tỉa chân mày ở nhà là em sợ xanh mặt vì dao thường lưỡi trần rất dễ cứa đỏ da hoặc lỡ tay cạo lệch mất dáng mày.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Từ hồi đổi qua combo hai cây dao cạo hai đầu màu tím nhám này thì đúng kiểu chân ái, giá rẻ bất ngờ mà dùng sướng tay hơn hẳn.",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "options": [
                "Điểm ăn tiền nhất nằm ở thiết kế hai đầu riêng biệt tích hợp trên cùng một thân dao nhám chống trượt, cầm chắc tay cực kỳ.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "safetest", "options": [
                "Cả hai lưỡi thép đều được bọc rãnh lưới bảo vệ siêu mịn, em thử miết trực tiếp trên da tay thế này vẫn êm ru không hề trầy xước.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "fuzz", "options": [
                "Khi muốn dọn lông tơ quanh trán, hai bên má hay ria mép trước lúc trang điểm, mọi người cứ dùng đầu bản to nghiêng nhẹ bốn mươi lăm độ.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Còn tới bước tỉa chi tiết đỉnh mày, đuôi mày và vùng bầu mắt hẹp thì xoay ngay sang đầu nhỏ mini, đi nét nào chuẩn nét đó.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Mọi người nhìn lớp lông tơ và râu vụn gom sạch trên tay nè, cạo xong sờ da láng mịn hẳn, đánh phấn nền ăn tiệp vào da không bị mốc.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "stubble", "options": [
                "Không chỉ chị em phụ nữ đâu, các anh nam dùng tỉa râu cằm, lông mày rậm với góc cánh mũi cũng cực kỳ gọn gàng và nhanh chóng.",
            ]},
            {"slot": "04_product_closeup", "options": [
                "Mỗi cây đều có đủ hai nắp đậy trong suốt kín đáo, dùng xong lau khô đậy lại là sạch bong, mang đi du lịch hay đi làm cực tiện.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Giá đang ưu đãi lẻ một cây chỉ mười bảy nghìn, lấy combo hai cây chỉ ba mươi hai nghìn kèm bốn nắp đậy dùng cả năm. Bấm ngay giỏ hàng màu cam bên dưới săn liền kẻo hết nha!",
            ]},
        ],
    },
    # === CROSS-CATEGORY UNIVERSAL HIGH-ROAS FRAMEWORKS (With Authentic Native Visual Overlays!) ===
    {
        "id": "cross01_cleaning_vs_fake",
        "category_group": "cross",
        "archetype": "跨类目(家居清洁爆款)·旧款vs新款极限打假对比流 [带红绿对比标签]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "01_hook_pain", "prefer_keyword": "oldpain", "overlay": {"type": "vs_badge", "tone": "red", "text": "DAO LƯỠI TRẦN CŨ: DỄ XƯỚC ĐỎ DA"}, "options": [
                "Dừng lại ngay! Đừng dùng mấy cây dao lưỡi trần rẻ tiền làm xước đỏ mặt nữa, so thử trực tiếp là thấy khác một trời một vực!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "overlay": {"type": "vs_badge", "tone": "green", "text": "DAO 2 ĐẦU LƯỚI BẢO VỆ AN TOÀN"}, "options": [
                "Bên này là em dao hai đầu tím nhám có răng lưới bảo vệ vi điểm, cầm chắc tay mà an toàn gấp mấy lần dao cũ.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "overlay": {"type": "vs_badge", "tone": "green", "text": "LƯỚT ÊM KHÔNG RÁT • SẠCH GỌN"}, "options": [
                "Lướt một đường nhẹ nhàng qua lông mày với lông tơ má là sạch bóng, không hề châm chích hay đỏ rát.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Nhìn đống lông vụn sạch bong trên tay là hiểu vì sao ai đổi sang loại này xong đều vứt hết dao cũ!",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Một cây mười bảy nghìn, hai cây ba mươi hai nghìn ở giỏ hàng màu cam, đổi ngay kẻo tiếc nha!",
            ]},
        ],
    },
    {
        "id": "cross02_3c_micro_tech",
        "category_group": "cross",
        "archetype": "跨类目(3C数码爆款)·微距防割黑科技结构拆解流 [带参数HUD标牌]",
        "voice": "vi-VN-NamMinhNeural",
        "beats": [
            {"slot": "04_product_closeup", "prefer_keyword": "dualhead", "overlay": {"type": "tech_hud", "title": "CẤU TRÚC LƯỚI VI ĐIỂM 0.1mm", "sub": "Rãnh bảo vệ chống phạm biểu bì da"}, "options": [
                "Tại sao cùng là lưỡi thép mà cây dao tím này miết trên tay không đứt còn dao thường sơ sẩy là chảy máu?",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "safetest", "overlay": {"type": "tech_hud", "title": "TEST THỰC TẾ TRÊN DA", "sub": "Gạt khô trực tiếp êm ru không trầy"}, "options": [
                "Bí mật nằm ở lớp lưới chắn vi điểm bọc sát mép lưỡi, chỉ cho sợi lông lọt qua chứ không chạm sâu vào biểu bì da.",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "overlay": {"type": "tech_hud", "title": "THIẾT KẾ 2 ĐẦU CHUYÊN BIỆT", "sub": "Đầu lớn cạo má • Đầu mini tỉa mày/mũi"}, "options": [
                "Kết hợp cấu trúc hai đầu một to một nhỏ giúp vừa cạo diện rộng vừa tỉa góc hẹp chuẩn từng milimet.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Công nghệ gọn nhẹ giá chỉ mười bảy nghìn một cây, combo hai cây ba mươi hai nghìn ngay giỏ hàng bên dưới!",
            ]},
        ],
    },
    {
        "id": "cross03_live_comment_clapback",
        "category_group": "cross",
        "archetype": "跨类目(评论区回复爆款)·质疑评论贴纸现场实测流 [带原生评论气泡]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "overlay": {"type": "comment_reply", "user": "minhanh_99", "text": "17k chắc dao cùn lắm cạo sao nổi, sợ xước mặt quá..."}, "options": [
                "Hôm qua có bạn bình luận bảo dao mười bảy nghìn chắc cùn lắm cạo không nổi đâu, nay em test trực tiếp trước camera luôn nha!",
            ]},
            {"slot": "02_action_demo", "montage_cuts": 2, "overlay": {"type": "vs_badge", "tone": "green", "text": "TEST TRỰC TIẾP: ĐI KHÔ VẪN NGỌT"}, "options": [
                "Nhìn kỹ nè, không cần bọt không cần kem gì hết, đi khô nhẹ tay qua chân mày với lông mặt vẫn đứt ngọt lịm.",
            ]},
            {"slot": "03_proof_result", "prefer_keyword": "hairproof", "options": [
                "Đó, gom sạch nguyên lớp lông tơ trên tay luôn chứ đùa à, lại còn có lưới bảo vệ êm ru không hề rát da!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "options": [
                "Cây hai đầu tím nhám kèm nắp đậy đàng hoàng mà lấy combo hai cây tính ra có mười sáu nghìn một cây.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Bấm giỏ hàng màu cam đặt thử đi, nhận hàng test xong đảm bảo quay lại khen tới tấp nha!",
            ]},
        ],
    },
    {
        "id": "cross04_couple_skit_reversal",
        "category_group": "cross",
        "archetype": "跨类目(剧情反转爆款)·老公偷用修眉刀真香种草流 [带顶部POV剧情条]",
        "voice": "vi-VN-HoaiMyNeural",
        "beats": [
            {"slot": "02_action_demo", "prefer_keyword": "stubble", "overlay": {"type": "pov_banner", "text": "POV: Mua dao tỉa mày mà chồng dùng ghiền hơn vợ"}, "options": [
                "Mua cây dao tỉa chân mày về để bàn trang điểm mà quay đi quay lại thấy ông chồng cầm tỉa râu mép với lông mũi mê mẩn luôn!",
            ]},
            {"slot": "04_product_closeup", "prefer_keyword": "twopack", "overlay": {"type": "vs_badge", "tone": "green", "text": "COMBO 2 CÂY 32.000₫ • CHIA ĐÔI VỆ SINH"}, "options": [
                "May mà lúc đặt em khôn lấy luôn combo hai cây ba mươi hai nghìn, mỗi đứa một cây có nắp đậy riêng khỏi giành nhau.",
            ]},
            {"slot": "02_action_demo", "prefer_keyword": "brow", "options": [
                "Vợ dùng đầu nhỏ tỉa mày với dọn lông tơ trước khi đánh nền cực ăn phấn, chồng dùng cạo râu cằm gọn gàng tức thì.",
            ]},
            {"slot": "05_ending_packshot", "options": [
                "Lẻ mười bảy nghìn, hai cây chỉ ba mươi hai nghìn quá hời cho cả hai vợ chồng, bấm giỏ hàng chốt liền nha!",
            ]},
        ],
    },
]


def load_all_frameworks(sku_dir: Path, profile: dict, group_filter: str = "all", framework_id: str = "") -> list[dict]:
    """Combine Native Category frameworks + Cross-Category Viral frameworks + AI/FastMoss Cloned frameworks.
    Supports filtering by group_filter ('all' | 'native' | 'cross' | 'cloned') or targeting an exact framework_id!
    """
    out: list[dict] = []
    seen_ids: set[str] = set()

    # 1. Cloned viral frameworks (from FastMoss top-sellers / AI storyboard cloner)
    vf_path = sku_dir / "viral_frameworks.json"
    if vf_path.exists():
        try:
            cloned = json.loads(vf_path.read_text(encoding="utf-8"))
            for fw in cloned:
                fid = fw.get("id", "")
                if fid and fid not in seen_ids and fw.get("beats"):
                    item = {**fw, "category_group": fw.get("category_group", "cloned")}
                    out.append(item)
                    seen_ids.add(fid)
        except Exception:
            pass

    # 2. Built-in Native & Cross-Category frameworks
    is_razor = "dao cạo" in profile.get("product_name_vi", "").lower() or "修眉刀" in profile.get("product_name_zh", "")
    cross_ids = {"fw03_rapid_ugc_mashup", "fw09_price_anchor_milk_tea", "fw11_closeup_satisfying_shave", "cross01_cleaning_vs_fake", "cross02_3c_micro_tech", "cross03_live_comment_clapback", "cross04_couple_skit_reversal"}
    if is_razor:
        for fw in BUILTIN_EYEBROW_FRAMEWORKS:
            if fw["id"] not in seen_ids:
                grp = fw.get("category_group") or ("cross" if fw["id"] in cross_ids else "native")
                out.append({**fw, "category_group": grp})
                seen_ids.add(fw["id"])
    else:
        # For non-razor new SKUs, still include cross-category templates if present in viral_frameworks or shot_templates
        pass

    # 3. SKU's own shot_templates (Native)
    for tpl in profile.get("shot_templates", []):
        tid = tpl.get("id", f"tpl_{len(out)+1}")
        if tid not in seen_ids:
            out.append({
                "id": tid,
                "category_group": "native",
                "archetype": tpl.get("name", tid),
                "voice": tpl.get("voice"),
                "beats": [{"slot": b["slot"], "prefer_keyword": b.get("prefer_keyword"), "options": [b["text"]]} for b in tpl.get("beats", [])],
            })
            seen_ids.add(tid)

    # Apply exact framework_id or category_group filter
    if framework_id:
        exact = [x for x in out if x.get("id") == framework_id]
        if exact:
            return exact
    if group_filter in ("native", "cross", "cloned"):
        filtered = [x for x in out if x.get("category_group") == group_filter]
        if filtered:
            return filtered

    # When 'all', interleave cross -> native -> cloned so every batch tests all 3 pillars!
    by_g = [
        [x for x in out if x.get("category_group") == "cross"],
        [x for x in out if x.get("category_group") == "native"],
        [x for x in out if x.get("category_group") == "cloned"],
    ]
    interleaved = []
    while any(by_g):
        for bucket in by_g:
            if bucket:
                interleaved.append(bucket.pop(0))
    return interleaved or out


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
            "overlay": b.get("overlay"),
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
