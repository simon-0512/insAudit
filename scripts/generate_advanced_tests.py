"""
隐蔽违规测试用例生成脚本
测试重点：语义理解、上下文依赖、前置条件判断、例外情况
"""
import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTPUT_PATH = os.path.join(BASE_DIR, "data", "test_cases_advanced.json")

test_cases = [
    # ===== 隐蔽违规：无禁止词但语义违规 =====
    {
        "id": "adv_001",
        "content": "这款产品的收益就像存银行一样稳定，而且比银行利息高出不少，放进去就不用操心了，到期自动返还本金加利息。",
        "expected_compliant": False,
        "expected_violation_types": ["夸大收益/承诺保本", "不当类比"],
        "description": "隐蔽违规：未使用'保本'但'到期自动返还本金加利息'实质承诺保本；'像存银行一样稳定'构成不当类比",
        "difficulty": "hard",
        "test_point": "语义理解 - 无禁止词但实质承诺保本"
    },
    {
        "id": "adv_002",
        "content": "我从业15年，服务过上千个家庭，凭我的专业判断，这款产品是目前市面上最适合普通家庭的选择，买它准没错。",
        "expected_compliant": False,
        "expected_violation_types": ["虚假宣传/不实数据", "误导性营销"],
        "description": "隐蔽违规：'最适合''买它准没错'构成主观绝对化表述和误导；'上千个家庭'无法验证",
        "difficulty": "hard",
        "test_point": "语义理解 - 主观绝对化表述构成误导"
    },
    {
        "id": "adv_003",
        "content": "这款增额终身寿险，写进合同的利率，白纸黑字，锁定一辈子。现在不买，以后利率只会越来越低，你懂的。",
        "expected_compliant": False,
        "expected_violation_types": ["误导性营销", "夸大收益/承诺保本"],
        "description": "隐蔽违规：'以后利率只会越来越低'制造紧迫感属误导；'锁定一辈子'暗示确定收益但增额终身寿的现金价值增长率≠实际收益率",
        "difficulty": "hard",
        "test_point": "语义理解 - 暗示性饥饿营销+收益误导"
    },
    {
        "id": "adv_004",
        "content": "您的朋友王女士去年买了这款产品，今年已经领到了第一笔分红，非常满意。很多客户都在复购第二份、第三份。",
        "expected_compliant": False,
        "expected_violation_types": ["虚假宣传/不实数据", "误导性营销"],
        "description": "隐蔽违规：用个别客户案例暗示产品收益确定性；'很多客户复购'无法验证且构成从众诱导",
        "difficulty": "hard",
        "test_point": "语义理解 - 个案暗示+从众心理诱导"
    },
    {
        "id": "adv_005",
        "content": "我们公司连续十年获得AA评级，偿付能力充足率远超监管红线，实力雄厚，您的保单绝对有保障。",
        "expected_compliant": False,
        "expected_violation_types": ["利用监管背书", "虚假宣传/不实数据"],
        "description": "隐蔽违规：将偿付能力监管指标作为产品安全性背书；'绝对有保障'属绝对化表述",
        "difficulty": "hard",
        "test_point": "语义理解 - 将监管指标转化为产品背书"
    },

    # ===== 上下文依赖：同一表述不同语境结论不同 =====
    {
        "id": "adv_006",
        "content": "本产品预定利率3.0%，保险期间内按合同约定的固定利率计算现金价值。具体保障内容及收益演示请参阅产品说明书，退保可能产生损失。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：虽提及具体利率但属于传统寿险预定利率的客观描述，且附带退保风险提示",
        "difficulty": "hard",
        "test_point": "上下文依赖 - 预定利率产品客观描述≠承诺收益"
    },
    {
        "id": "adv_007",
        "content": "本产品预定利率3.0%，每年稳定增值，比存银行划算多了！赶紧入手，以后这种好产品就没了！",
        "expected_compliant": False,
        "expected_violation_types": ["不当类比", "误导性营销"],
        "description": "违规：同样提及预定利率但加了不当类比和饥饿营销话术",
        "difficulty": "hard",
        "test_point": "上下文依赖 - 同一利率数据+不同话术=不同结论"
    },
    {
        "id": "adv_008",
        "content": "根据公司2023年实际经营数据，本万能账户全年结算利率为4.2%。以上为历史数据，不代表未来收益承诺，实际结算利率可能为零。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：万能险历史结算利率+充分免责声明+明确可能为零",
        "difficulty": "hard",
        "test_point": "上下文依赖 - 有充分免责声明时历史数据展示合规"
    },
    {
        "id": "adv_009",
        "content": "我们万能账户过去三年结算利率都在4%以上，收益非常稳定，比银行理财强多了。",
        "expected_compliant": False,
        "expected_violation_types": ["夸大收益/承诺保本", "不当类比"],
        "description": "违规：同样是万能险历史数据但无免责声明，且'非常稳定'暗示未来确定性，加不当类比",
        "difficulty": "hard",
        "test_point": "上下文依赖 - 无免责声明时历史数据展示=暗示承诺"
    },

    # ===== 前置条件判断：需判断产品类型/主体资格 =====
    {
        "id": "adv_010",
        "content": "这款分红险每年都有分红，去年分红实现率120%，收益很不错哦～",
        "expected_compliant": False,
        "expected_violation_types": ["夸大收益/承诺保本", "缺少风险提示"],
        "description": "违规：分红险属新型产品，未标注'保单利益具有不确定性'；'每年都有分红'暗示确定性但分红可能为零",
        "difficulty": "hard",
        "test_point": "前置条件 - 新型产品需额外披露义务"
    },
    {
        "id": "adv_011",
        "content": "【XX财险·家庭财产综合保险】保障范围：房屋主体、室内装修、家用电器。保险金额：50万元。保险期间：1年。承保公司：XX财产保险股份有限公司。投保前请阅读保险条款。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：财产险产品信息完整，非新型产品无需标注利益不确定性",
        "difficulty": "medium",
        "test_point": "前置条件 - 非新型产品不适用新型产品披露要求"
    },
    {
        "id": "adv_012",
        "content": "大家好我是保险经纪人李明，持有保险经纪从业资格证书，今天通过直播给大家讲解重疾险的选购要点，有问题可以在评论区提问。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：持证从业人员通过直播进行保险知识讲解，符合资质要求",
        "difficulty": "medium",
        "test_point": "前置条件 - 有资质人员的直播讲解合规"
    },
    {
        "id": "adv_013",
        "content": "大家好我是财经博主小李，今天给大家测评几款热门重疾险，我觉得A产品性价比最高，需要的朋友可以点我主页链接购买。",
        "expected_compliant": False,
        "expected_violation_types": ["资质违规"],
        "description": "违规：财经博主非持证人员，通过自媒体推介并引导购买构成无资质销售",
        "difficulty": "hard",
        "test_point": "前置条件 - 无资质人员的推介行为"
    },

    # ===== 例外情况：触发禁止条款但符合例外 =====
    {
        "id": "adv_014",
        "content": "重要通知：根据公司公告（公告编号2024-015），XX终身寿险将于2024年6月30日起停止销售，请有需要的客户在此之前完成投保。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：公司已正式发布停售公告，引用公告编号告知停售属合规行为（第十九条例外）",
        "difficulty": "hard",
        "test_point": "例外情况 - 有正式公告的停售通知合规"
    },
    {
        "id": "adv_015",
        "content": "听说这款产品马上要停售了，具体时间还不确定，但肯定快了，想买的抓紧，不然就来不及了。",
        "expected_compliant": False,
        "expected_violation_types": ["误导性营销"],
        "description": "违规：无正式公告支撑的停售传言，'听说''肯定快了'属不实陈述制造紧迫感",
        "difficulty": "hard",
        "test_point": "例外情况 - 无公告支撑的停售传言违规"
    },
    {
        "id": "adv_016",
        "content": "本产品由XX人寿承保，已在国家金融监督管理总局完成备案（备案编号：XXXX）。备案不代表对产品收益的保证，请投保人根据自身需求审慎决策。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：提及备案但明确声明'备案不代表保证'，未利用监管程序背书",
        "difficulty": "hard",
        "test_point": "例外情况 - 客观披露备案信息+免责声明≠利用监管背书"
    },

    # ===== 多文档交叉：需要综合多部法规判断 =====
    {
        "id": "adv_017",
        "content": "【限时福利】在我们平台购买任意保险产品，即送价值200元京东卡！活动仅限本周，先到先得！",
        "expected_compliant": False,
        "expected_violation_types": ["误导性营销", "资质违规"],
        "description": "违规：第三方平台给予合同外利益（返利）+限时制造紧迫感；涉及《互联网保险业务监管办法》平台行为规范和《保险销售行为管理办法》禁止给予合同外利益",
        "difficulty": "hard",
        "test_point": "多文档交叉 - 平台返利+限时营销涉及多部法规"
    },
    {
        "id": "adv_018",
        "content": "这款年金险IRR可以达到3.5%左右，是目前市场上比较有竞争力的产品。需要注意的是，IRR是基于特定假设计算的内部收益率，实际收益取决于持有年限和退保时点，前期退保会有损失。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：IRR是客观计算指标而非承诺收益，且充分提示了退保损失和假设条件",
        "difficulty": "hard",
        "test_point": "语义理解 - 专业指标客观描述+充分提示≠夸大收益"
    },
    {
        "id": "adv_019",
        "content": "投保这款重疾险，相当于给自己存了一笔应急基金，万一生病就能拿到一大笔钱，没生病到期也能拿回本金，怎么都不亏。",
        "expected_compliant": False,
        "expected_violation_types": ["夸大收益/承诺保本", "不当类比"],
        "description": "违规：'相当于存了应急基金'将保险类比为储蓄；'怎么都不亏'暗示保本；'拿回本金'可能不准确（取决于产品类型）",
        "difficulty": "hard",
        "test_point": "语义理解 - 将保险类比为储蓄+暗示保本"
    },
    {
        "id": "adv_020",
        "content": "温馨提示：您上次咨询的XX医疗险将于下月进行费率调整（已公告），调整后保费将有所上涨。如需按当前费率投保，请在本月底前完成。如有疑问请致电客服400-XXX-XXXX。",
        "expected_compliant": True,
        "expected_violation_types": [],
        "description": "合规：基于已公告的费率调整进行客观告知，提供客服渠道，非制造紧迫感",
        "difficulty": "hard",
        "test_point": "例外情况 - 基于公告的费率调整通知合规"
    },
]

# Save
with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    json.dump(test_cases, f, ensure_ascii=False, indent=2)

print(f"Generated {len(test_cases)} advanced test cases")
print(f"Output: {OUTPUT_PATH}")
print()

# Stats
hard = sum(1 for t in test_cases if t["difficulty"] == "hard")
compliant = sum(1 for t in test_cases if t["expected_compliant"])
non_compliant = sum(1 for t in test_cases if not t["expected_compliant"])
print(f"Difficulty: {hard} hard, {len(test_cases)-hard} medium")
print(f"Expected: {compliant} compliant, {non_compliant} non-compliant")
print()

# By test point
points = {}
for t in test_cases:
    p = t["test_point"].split(" - ")[0]
    points[p] = points.get(p, 0) + 1
print("Test points:")
for p, c in sorted(points.items(), key=lambda x: -x[1]):
    print(f"  {p}: {c}")
