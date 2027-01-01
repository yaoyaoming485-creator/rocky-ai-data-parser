# AngelConfig.xml 表结构报告

- 源文件: AngelConfig.xml
- 顶层元素数: 26
- 顶层元素(根节点)列表: data, ItemConfig, DazzleDressSet, ManorSeedConfig, SceneConfig, Plugins, root, AutoExec, FurnitureArray, Magics, StriveItemConfig, GuardianPetConf, tasks, GuideList, GameList, vipAvatar, spiritRect, xml, Title, SpiritConfig, SpiritSkillConfig, TaskList, SpiritBooks, SpiritEquipmentConfig, DazzleDress, TaskGroup

说明: 源文件由多个带 name 属性的顶层元素拼接而成, 没有单一根节点; 下表中的 name 即顶层元素的 name 属性值。

| 表 name | 根标签 | 记录总数 | 行元素(记录数) |
|---|---|---:|---|
| achieve_conf | data | 84 | title(84) |
| ItemConfig | ItemConfig | 7628 | Item(7628) |
| DazzleDressSet | DazzleDressSet | 70 | Set(70) |
| ManorSeedConfig | ManorSeedConfig | 124 | ManorSeedDes(124) |
| scene_conf | SceneConfig | 714 | SceneDes(714) |
| plugins_conf | Plugins | 164 | Plugin(164) |
| NewbieGuideConfig | root | 22 | guide(22) |
| AutoExec | AutoExec | 15 | Trigger(9), CallBack(4), Event(2) |
| FurnitureConstInfo | FurnitureArray | 1337 | Furniture(1337) |
| magic_conf | Magics | 83 | Magic(83) |
| striveItem_conf | StriveItemConfig | 7 | StriveItemDes(7) |
| guardianPet_conf | GuardianPetConf | 91 | propertyDes(40), consumeDes(39), lvPhaseDes(8), guardianPetDes(3), highestLv(1) |
| GrowUpTask | tasks | 309 | task(309) |
| GuideList | GuideList | 38 | Item(38) |
| GameList | GameList | 60 | Item(60) |
| guardianPetVipAvatar_conf | vipAvatar | 3 | avatarDes(3) |
| spiritRect_conf | spiritRect | 1003 | spirit(1003) |
| RoomList | xml | 11560 | Cell(11560) |
| Title_Conf | Title | 25 | title(25) |
| spirit_conf | SpiritConfig | 6587 | SpiritDes(6435), spiritSkinDes(99), groupTypeDes(32), PropertyDes(21) |
| spiritSkill_conf | SpiritSkillConfig | 4228 | SpiritSkillDes(4077), talentDes(138), PropertyDes(13) |
| TaskList | TaskList | 1725 | Task(1725) |
| SpiritBooks | SpiritBooks | 44 | SpiritBook(42), template(2) |
| spiritEquipment_conf | SpiritEquipmentConfig | 146 | EquipmentDes(136), PropertyDes(10) |
| DazzleDress | DazzleDress | 664 | item(664) |
| TaskGroup | TaskGroup | 1542 | Story(1380), Theme(161), PromotionList(1) |

## 各表字段结构

### achieve_conf
- 行元素 「title」 - 记录数 84
  - 属性: id, tips, type, endDate, startDate
  - 子元素: level
    - 「level」 的属性: id, label, total
- 脱敏样本(最多 5 条):
  - 「title」: {"id": "1", "tips": "成功捕获宠物数量达到$total$", "type": "1", "level": {"@attrs": {"id": "1", "label": "捕宠达人", "total": "1000"}}}
  - 「title」: {"id": "2", "tips": "使用果儿糖获得一只6项天赋均高于28的宠物", "type": "1", "level": {"@attrs": {"id": "1", "label": "果儿糖传奇", "total": "1"}}}
  - 「title」: {"id": "3", "tips": "使用果儿糖获得一只6项天赋相同的宠物", "type": "1", "level": {"@attrs": {"id": "1", "label": "纯属巧合", "total": "1"}}}
  - 「title」: {"id": "4", "tips": "成功捕获难度为5颗星的宠物数量达到$total$", "type": "1", "level": {"@attrs": {"id": "1", "label": "五星战队", "total": "50"}}}
  - 「title」: {"id": "5", "tips": "消耗10个以上的咕噜球捕获到宠物数量达到$total$", "type": "1", "level": {"@attrs": {"id": "1", "label": "烧钱的宠物", "total": "50"}}}

### ItemConfig
- 行元素 「Item」 - 记录数 7628
  - 属性: -
  - 子元素: ID, Name, Price, Desc, Unique, ExpireTime
    - 「ID」 的属性: -
    - 「Name」 的属性: -
    - 「Price」 的属性: -
    - 「Desc」 的属性: -
    - 「Unique」 的属性: -
    - 「ExpireTime」 的属性: -
- 脱敏样本(最多 5 条):
  - 「Item」: {"ID": "16842754", "Name": "小瓶HP药剂", "Price": "10", "Desc": "让宠物恢复30HP。", "Unique": "0", "ExpireTime": "0"}
  - 「Item」: {"ID": "16842755", "Name": "大瓶HP药剂", "Price": "100", "Desc": "让宠物恢复60HP。", "Unique": "0", "ExpireTime": "0"}
  - 「Item」: {"ID": "16842756", "Name": "特制HP药剂", "Price": "200", "Desc": "让宠物恢复100HP。", "Unique": "0", "ExpireTime": "0"}
  - 「Item」: {"ID": "16842757", "Name": "特效HP药剂", "Price": "300", "Desc": "让宠物恢复150HP。", "Unique": "0", "ExpireTime": "0"}
  - 「Item」: {"ID": "16842758", "Name": "超强HP药剂", "Price": "400", "Desc": "让宠物恢复200HP。", "Unique": "0", "ExpireTime": "0"}

### DazzleDressSet
- 行元素 「Set」 - 记录数 70
  - 属性: -
  - 子元素: id, name
    - 「id」 的属性: -
    - 「name」 的属性: -
- 脱敏样本(最多 5 条):
  - 「Set」: {"id": "1", "name": "黑龙魔导士"}
  - 「Set」: {"id": "2", "name": "绯红德鲁伊"}
  - 「Set」: {"id": "3", "name": "魔法学员"}
  - 「Set」: {"id": "4", "name": "王国骑士"}
  - 「Set」: {"id": "5", "name": "武神赵云"}

### ManorSeedConfig
- 行元素 「ManorSeedDes」 - 记录数 124
  - 属性: buyLevel, des, grownTime, harvestExpdes, harvestId, harvestN, id, linkName, name, seasonN, seedExp, src, proficiencyExp, proficiencyType, proficiencylv
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「ManorSeedDes」: {"buyLevel": "8", "des": "", "grownTime": "30", "harvestExpdes": "1", "harvestId": "100794372", "harvestN": "17", "id": "100728839", "linkName": "", "name": "白萝卜种子", "seasonN": "1", "seedExp": "1", "src": ""}
  - 「ManorSeedDes」: {"buyLevel": "12", "des": "", "grownTime": "45", "harvestExpdes": "1", "harvestId": "100794373", "harvestN": "20", "id": "100728840", "linkName": "", "name": "狗尾巴草种子", "seasonN": "1", "seedExp": "1", "src": ""}
  - 「ManorSeedDes」: {"buyLevel": "14", "des": "", "grownTime": "72", "harvestExpdes": "1", "harvestId": "100794370", "harvestN": "12", "id": "100728835", "linkName": "", "name": "胡萝卜种子", "seasonN": "1", "seedExp": "1", "src": ""}
  - 「ManorSeedDes」: {"buyLevel": "10", "des": "", "grownTime": "1440", "harvestExpdes": "2", "harvestId": "100794386", "harvestN": "16", "id": "100728856", "linkName": "", "name": "茄子种子", "seasonN": "1", "seedExp": "1", "src": ""}
  - 「ManorSeedDes」: {"buyLevel": "15", "des": "", "grownTime": "2880", "harvestExpdes": "3", "harvestId": "100794376", "harvestN": "25", "id": "100728855", "linkName": "", "name": "水稻种子", "seasonN": "1", "seedExp": "1", "src": ""}

### scene_conf
- 行元素 「SceneDes」 - 记录数 714
  - 属性: bgMusic, id, name, sceneVer, top, ver, allowData
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「SceneDes」: {"bgMusic": "new_67.swf|amb_7.swf", "id": "899", "name": "小游戏测试场景", "sceneVer": "1", "top": "899", "ver": "1.000"}
  - 「SceneDes」: {"bgMusic": "new_24.swf|amb_2.swf", "id": "10000", "name": "家园", "sceneVer": "1", "top": "389", "ver": "1.5051"}
  - 「SceneDes」: {"allowData": "true", "bgMusic": "new_00.swf|amb_3.swf", "id": "10001", "name": "轻风山", "sceneVer": "1", "top": "13", "ver": "2.50460"}
  - 「SceneDes」: {"allowData": "true", "bgMusic": "new_00.swf|amb_3.swf", "id": "10006", "name": "轻风山", "sceneVer": "1", "top": "13", "ver": "2.50460"}
  - 「SceneDes」: {"allowData": "true", "bgMusic": "new_00.swf|amb_3.swf", "id": "10002", "name": "魔法学院", "sceneVer": "1", "top": "13", "ver": "2.50460"}

### plugins_conf
- 行元素 「Plugin」 - 记录数 164
  - 属性: label, name, version, domain
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「Plugin」: {"label": "登录插件", "name": "Login", "version": "0666ec9b"}
  - 「Plugin」: {"label": "控制栏", "name": "ControlBar", "version": "60420"}
  - 「Plugin」: {"domain": "current", "label": "效果包", "name": "Effect", "version": "60450"}
  - 「Plugin」: {"label": "世界地图", "name": "WorldMap", "version": "60450"}
  - 「Plugin」: {"label": "洛克家园", "name": "Home", "version": "60450"}

### NewbieGuideConfig
- 行元素 「guide」 - 记录数 22
  - 属性: sceneId, stepId, triggerMode
  - 子元素: step
    - 「step」 的属性: -
- 脱敏样本(最多 5 条):
  - 「guide」: {"sceneId": "10005", "stepId": "0", "triggerMode": "1", "step": [{"customStep": {"@attrs": {"desc": "隐藏玩家、界面", "doWhat": "hideAll"}}}, {"app": {"@attrs": {"desc": "新世界新手引导第一段1", "url": "newbieGuide/NewWorldGuide001-1"}}}, {"changeStepId": {"@attrs": {"value": "1"}}, "customStep": {"@attrs": {"desc":
  - 「guide」: {"sceneId": "10005", "stepId": "1", "triggerMode": "1", "step": [{"app": {"@attrs": {"desc": "新世界新手引导第一段2", "url": "newbieGuide/NewWorldGuide001-2"}}}, {"changeStepId": {"@attrs": {"value": "2"}}, "customStep": {"@attrs": {"desc": "下一步", "doWhat": "nothing"}}}]}
  - 「guide」: {"sceneId": "10005", "stepId": "2", "triggerMode": "1", "step": [{"app": {"@attrs": {"desc": "新世界新手引导第二段1", "url": "newbieGuide/NewWorldGuide002-1"}}}, {"changeStepId": {"@attrs": {"value": "3"}}, "customStep": {"@attrs": {"desc": "战斗结束请求奖励", "doWhat": "requestCombatReward"}}}]}
  - 「guide」: {"sceneId": "10005", "stepId": "3", "triggerMode": "1", "step": [{"app": {"@attrs": {"desc": "新世界新手引导第二段2", "url": "newbieGuide/NewWorldGuide002-2"}}}, {"combat": {"@attrs": {"id": "801301", "name": "火苗龙"}}}, {"changeStepId": {"@attrs": {"value": "4"}}, "customStep": {"@attrs": {"desc": "战斗结束请求奖励", 
  - 「guide」: {"sceneId": "10005", "stepId": "4", "triggerMode": "1", "step": [{"app": {"@attrs": {"desc": "新世界新手引导第二段3", "url": "newbieGuide/NewWorldGuide002-3"}}}, {"combat": {"@attrs": {"id": "801302", "name": "果冻"}}}, {"changeStepId": {"@attrs": {"value": "5"}}, "customStep": {"@attrs": {"desc": "战斗结束请求奖励", "

### AutoExec
- 行元素 「Trigger」 - 记录数 9
  - 属性: ids, once, type
  - 子元素: Click
    - 「Click」 的属性: event, cache, isModal, name, src, winPos, params
- 行元素 「CallBack」 - 记录数 4
  - 属性: args, call, condition, on
  - 子元素: -
- 行元素 「Event」 - 记录数 2
  - 属性: on, condition
  - 子元素: PluginNode
    - 「PluginNode」 的属性: name, isCall
- 脱敏样本(最多 5 条):
  - 「Trigger」: {"ids": "2007,13", "once": "true", "type": "enterRoom", "Click": {"@attrs": {"event": "onRunScript"}, "Script": [{"@attrs": {"label": "default", "src": "activityApp://VipLogin/apps/VipLoginApp", "type": "asWindow", "winPos": "0|0"}, "Default": {"Goto": {"@attrs": {"value": "index_1"}}}}, {"@attrs": 
  - 「Trigger」: {"ids": "190", "once": "true", "type": "enterRoom", "Click": {"@attrs": {"cache": "true", "event": "onOpenAsWin", "isModal": "false", "name": "", "src": "activityApp://ClubDanceGetPushInfo/apps/ClubDanceGetPushInfoApp", "winPos": "0|0"}}}
  - 「Trigger」: {"ids": "103,105,109", "once": "true", "type": "enterRoom", "Click": {"@attrs": {"event": "onPluginCall", "params": "onGuaguaRabbitDiscipline"}}}
  - 「Trigger」: {"ids": "47,35,54,45", "once": "true", "type": "enterRoom", "Click": {"@attrs": {"event": "onPluginCall", "params": "onEvolutionOfSprite"}}}
  - 「Trigger」: {"ids": "240,241,242", "once": "true", "type": "enterRoom", "Click": {"@attrs": {"event": "onPluginCall", "params": "SceneJumper"}}}

### FurnitureConstInfo
- 行元素 「Furniture」 - 记录数 1337
  - 属性: -
  - 子元素: id, name, info, recycleMaterialArray, rechargeMoneyPerDay, settleType, comfortable, settleLayer, funcType, expireTime, buildLevel, sendExp, buildEnergy, buildMaterialArray, productArray
    - 「id」 的属性: -
    - 「name」 的属性: -
    - 「info」 的属性: -
    - 「recycleMaterialArray」 的属性: -
    - 「rechargeMoneyPerDay」 的属性: -
    - 「settleType」 的属性: -
    - 「comfortable」 的属性: -
    - 「settleLayer」 的属性: -
    - 「funcType」 的属性: -
    - 「expireTime」 的属性: -
    - 「buildLevel」 的属性: -
    - 「sendExp」 的属性: -
    - 「buildEnergy」 的属性: -
    - 「buildMaterialArray」 的属性: -
    - 「productArray」 的属性: -
- 脱敏样本(最多 5 条):
  - 「Furniture」: {"id": "120000001", "name": "宠物仓库", "info": "对于背包中放不下的宠物，可以选择放入宠物仓库", "recycleMaterialArray": "", "rechargeMoneyPerDay": "0", "settleType": "102", "comfortable": "0", "settleLayer": "25", "funcType": "0", "expireTime": "0", "buildLevel": "0", "sendExp": "0", "buildEnergy": "0", "buildMaterialArray":
  - 「Furniture」: {"id": "120000002", "name": "试炼之途", "info": "草、水、石、火、冰、电、翼、幽、机械、龙十大徽章的试炼之途", "recycleMaterialArray": "", "rechargeMoneyPerDay": "0", "settleType": "101", "comfortable": "0", "settleLayer": "15", "funcType": "0", "expireTime": "0", "buildLevel": "0", "sendExp": "0", "buildEnergy": "0", "buildMaterial
  - 「Furniture」: {"id": "120000003", "name": "宠物图鉴", "info": "宠物图鉴记录了你遇到的所有宠物。", "recycleMaterialArray": "", "rechargeMoneyPerDay": "0", "settleType": "102", "comfortable": "0", "settleLayer": "25", "funcType": "0", "expireTime": "0", "buildLevel": "0", "sendExp": "0", "buildEnergy": "0", "buildMaterialArray": "", "
  - 「Furniture」: {"id": "120000004", "name": "宠物蛋箱", "info": "用于存放宠物蛋，也能够接受好友赠送的宠物蛋。", "recycleMaterialArray": "", "rechargeMoneyPerDay": "0", "settleType": "103", "comfortable": "0", "settleLayer": "35", "funcType": "0", "expireTime": "0", "buildLevel": "0", "sendExp": "0", "buildEnergy": "0", "buildMaterialArray":
  - 「Furniture」: {"id": "120000005", "name": "家园锻炼报告", "info": "展示宠物锻炼的成果，让你更清楚的了解宠物的成长。", "recycleMaterialArray": "", "rechargeMoneyPerDay": "0", "settleType": "101", "comfortable": "0", "settleLayer": "19", "funcType": "0", "expireTime": "0", "buildLevel": "0", "sendExp": "0", "buildEnergy": "0", "buildMaterialArr

### magic_conf
- 行元素 「Magic」 - 记录数 83
  - 属性: dur, id, itemID, name, target, type, actionType, app
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「Magic」: {"dur": "0", "id": "257", "itemID": "67174444", "name": "避水咒", "target": "0", "type": "1"}
  - 「Magic」: {"dur": "0", "id": "514", "itemID": "67174459", "name": "扫帚飞行", "target": "0", "type": "1"}
  - 「Magic」: {"actionType": "4", "dur": "10", "id": "771", "itemID": "006", "name": "液化术", "target": "1", "type": "3"}
  - 「Magic」: {"actionType": "6291456", "id": "1027", "itemID": "001", "name": "星星魔法", "target": "3", "type": "4"}
  - 「Magic」: {"actionType": "2", "app": "AlchemyApp", "dur": "0", "id": "1281", "itemID": "67174460", "name": "炼金术", "target": "0", "type": "5"}

### striveItem_conf
- 行元素 「StriveItemDes」 - 记录数 7
  - 属性: GHP, GMA, GMD, GPA, GPD, GSP, id, name, type, src
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「StriveItemDes」: {"GHP": "1", "GMA": "0", "GMD": "0", "GPA": "0", "GPD": "0", "GSP": "0", "id": "17563653", "name": "精力之果", "type": "2"}
  - 「StriveItemDes」: {"GHP": "0", "GMA": "0", "GMD": "0", "GPA": "1", "GPD": "0", "GSP": "0", "id": "17563652", "name": "攻击之果", "type": "2"}
  - 「StriveItemDes」: {"GHP": "0", "GMA": "0", "GMD": "0", "GPA": "0", "GPD": "1", "GSP": "0", "id": "17563651", "name": "防御之果", "type": "2"}
  - 「StriveItemDes」: {"GHP": "0", "GMA": "1", "GMD": "0", "GPA": "0", "GPD": "0", "GSP": "0", "id": "17563655", "name": "魔攻之果", "type": "2"}
  - 「StriveItemDes」: {"GHP": "0", "GMA": "0", "GMD": "1", "GPA": "0", "GPD": "0", "GSP": "0", "id": "17563654", "name": "魔抗之果", "type": "2"}

### guardianPet_conf
- 行元素 「propertyDes」 - 记录数 40
  - 属性: attack, defend, energy, lv, magicAttack, magicDefend, needLvToNextPhase, phase
  - 子元素: -
- 行元素 「consumeDes」 - 记录数 39
  - 属性: consume, lv
  - 子元素: -
- 行元素 「lvPhaseDes」 - 记录数 8
  - 属性: lv, phase
  - 子元素: -
- 行元素 「guardianPetDes」 - 记录数 3
  - 属性: description, id, name
  - 子元素: -
- 行元素 「highestLv」 - 记录数 1
  - 属性: value
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「propertyDes」: {"attack": "1", "defend": "1", "energy": "1", "lv": "1", "magicAttack": "1", "magicDefend": "1", "needLvToNextPhase": "5", "phase": "1"}
  - 「propertyDes」: {"attack": "2", "defend": "2", "energy": "2", "lv": "2", "magicAttack": "2", "magicDefend": "2", "needLvToNextPhase": "5", "phase": "1"}
  - 「propertyDes」: {"attack": "3", "defend": "3", "energy": "3", "lv": "3", "magicAttack": "3", "magicDefend": "3", "needLvToNextPhase": "5", "phase": "1"}
  - 「propertyDes」: {"attack": "4", "defend": "4", "energy": "4", "lv": "4", "magicAttack": "4", "magicDefend": "4", "needLvToNextPhase": "5", "phase": "1"}
  - 「propertyDes」: {"attack": "7", "defend": "7", "energy": "7", "lv": "5", "magicAttack": "7", "magicDefend": "7", "needLvToNextPhase": "10", "phase": "2"}

### GrowUpTask
- 行元素 「task」 - 记录数 309
  - 属性: -
  - 子元素: id, name, type, subtype, repeated, next_task, level_limit, prior_task, energy, money, exp, title, reward, condition_num
    - 「id」 的属性: -
    - 「name」 的属性: -
    - 「type」 的属性: -
    - 「subtype」 的属性: -
    - 「repeated」 的属性: -
    - 「next_task」 的属性: -
    - 「level_limit」 的属性: -
    - 「prior_task」 的属性: -
    - 「energy」 的属性: -
    - 「money」 的属性: -
    - 「exp」 的属性: -
    - 「title」 的属性: -
    - 「reward」 的属性: -
    - 「condition_num」 的属性: -
- 脱敏样本(最多 5 条):
  - 「task」: {"id": "20001", "name": "mMagic", "type": "14", "subtype": "", "repeated": "", "next_task": "20002", "level_limit": "0", "prior_task": "", "energy": "0", "money": "100", "exp": "3000", "title": "", "reward": [{"type": "", "id": "", "count": ""}, {"type": "", "id": "", "count": ""}, {"type": "", "id"
  - 「task」: {"id": "20002", "name": "", "type": "14", "subtype": "", "repeated": "", "next_task": "20003", "level_limit": "0", "prior_task": "", "energy": "0", "money": "100", "exp": "3500", "title": "", "reward": [{"type": "", "id": "", "count": ""}, {"type": "", "id": "", "count": ""}, {"type": "", "id": "", 
  - 「task」: {"id": "20003", "name": "", "type": "14", "subtype": "", "repeated": "", "next_task": "20004", "level_limit": "0", "prior_task": "", "energy": "0", "money": "100", "exp": "4000", "title": "", "reward": [{"type": "1", "id": "16842754", "count": "2"}, {"type": "1", "id": "16908290", "count": "2"}, {"t
  - 「task」: {"id": "20004", "name": "", "type": "14", "subtype": "", "repeated": "", "next_task": "20005", "level_limit": "0", "prior_task": "", "energy": "0", "money": "100", "exp": "4500", "title": "", "reward": [{"type": "1", "id": "16842754", "count": "2"}, {"type": "1", "id": "16908290", "count": "2"}, {"t
  - 「task」: {"id": "20005", "name": "", "type": "14", "subtype": "", "repeated": "", "next_task": "20006", "level_limit": "0", "prior_task": "", "energy": "0", "money": "100", "exp": "5000", "title": "", "reward": [{"type": "1", "id": "16842754", "count": "2"}, {"type": "1", "id": "16908290", "count": "2"}, {"t

### GuideList
- 行元素 「Item」 - 记录数 38
  - 属性: iconType, id, name, ossId, sign, src, type
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「Item」: {"iconType": "0", "id": "1", "name": "洛克游戏园", "ossId": "32", "sign": "1", "src": "", "type": "1"}
  - 「Item」: {"iconType": "0", "id": "2", "name": "农场种植小技巧", "ossId": "33", "sign": "0", "src": "guide002.swf", "type": "1"}
  - 「Item」: {"iconType": "0", "id": "3", "name": "对战！锻炼宠物", "ossId": "34", "sign": "0", "src": "guide003.swf", "type": "1"}
  - 「Item」: {"iconType": "0", "id": "4", "name": "洛克激战赛", "ossId": "35", "sign": "0", "src": "guide004.swf", "type": "1"}
  - 「Item」: {"iconType": "0", "id": "5", "name": "谜之岛智慧大比拼", "ossId": "36", "sign": "0", "src": "guide005.swf", "type": "1"}

### GameList
- 行元素 「Item」 - 记录数 60
  - 属性: iconType, id, inGuide, name, sceneId, tips, type
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「Item」: {"iconType": "0", "id": "2013", "inGuide": "1", "name": "赞美的乐章", "sceneId": "19", "tips": "弹钢琴，演奏你的乐章，准备好了吗？来一起演奏吧！", "type": "3"}
  - 「Item」: {"iconType": "0", "id": "2146", "inGuide": "1", "name": "包粽子喽", "sceneId": "179", "tips": "每年的端午节，都要包粽子，快来一起包粽子吧！", "type": "3"}
  - 「Item」: {"iconType": "0", "id": "2132", "inGuide": "1", "name": "圣诞节送礼物", "sceneId": "44", "tips": "圣诞节彼得大道出现神秘的马车，哪里到底发生了什么？", "type": "3"}
  - 「Item」: {"iconType": "0", "id": "2035", "inGuide": "1", "name": "海洋之音", "sceneId": "37", "tips": "海洋中有很多美妙的音符，快来收集音符吧。", "type": "3"}
  - 「Item」: {"iconType": "0", "id": "2058", "inGuide": "1", "name": "ROCO皇家舞会", "sceneId": "99", "tips": "穿上节日的盛装，和王室的伙伴们一起翩翩起舞吧。", "type": "3"}

### guardianPetVipAvatar_conf
- 行元素 「avatarDes」 - 记录数 3
  - 属性: curLv, id, name, needVipLv, status
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「avatarDes」: {"curLv": "1", "id": "1000001", "name": "达尔多", "needVipLv": "0", "status": "2"}
  - 「avatarDes」: {"curLv": "1", "id": "1000002", "name": "然德尔", "needVipLv": "1", "status": "2"}
  - 「avatarDes」: {"curLv": "1", "id": "1000003", "name": "丹迪", "needVipLv": "1", "status": "2"}

### spiritRect_conf
- 行元素 「spirit」 - 记录数 1003
  - 属性: endTime, id, lv, name, scene, startTime, isAct
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「spirit」: {"endTime": "", "id": "237", "lv": "LV.60", "name": "格斗小五", "scene": "20101", "startTime": ""}
  - 「spirit」: {"endTime": "", "id": "240", "lv": "LV.60", "name": "小火猴", "scene": "20101", "startTime": ""}
  - 「spirit」: {"endTime": "", "id": "240", "lv": "LV.61", "name": "小火猴", "scene": "20102", "startTime": ""}
  - 「spirit」: {"endTime": "", "id": "237", "lv": "LV.61", "name": "格斗小五", "scene": "20102", "startTime": ""}
  - 「spirit」: {"endTime": "", "id": "237", "lv": "LV.62", "name": "格斗小五", "scene": "20103", "startTime": ""}

### RoomList
- 行元素 「Cell」 - 记录数 11560
  - 属性: -
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「Cell」: {}
  - 「Cell」: {}
  - 「Cell」: {}
  - 「Cell」: {}
  - 「Cell」: {}

### Title_Conf
- 行元素 「title」 - 记录数 25
  - 属性: id, titleName
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「title」: {"id": "0", "titleName": "训练师学徒"}
  - 「title」: {"id": "1", "titleName": "见习训练师"}
  - 「title」: {"id": "2", "titleName": "宠物训练师"}
  - 「title」: {"id": "3", "titleName": "宠物研究员"}
  - 「title」: {"id": "4", "titleName": "宠物学者"}

### spirit_conf
- 行元素 「SpiritDes」 - 记录数 6435
  - 属性: EvolutionFormID, EvolutiontoIDs, Mtype, catchrate, color, description, endTime, evolution, expType, features, firstID, fy, getForm, group, habitat, height, iconSrc, id, interest, isInBook, mg, mk, mspeed, name, previewSrc, propoLevel, sd, skinnum, sm, src, state, weight, wg, startTime, condition, requireLevel, reward, sceneId, ecatchrate, atchrate
  - 子元素: -
- 行元素 「spiritSkinDes」 - 记录数 99
  - 属性: description, getForm, id, name, quality
  - 子元素: -
- 行元素 「groupTypeDes」 - 记录数 32
  - 属性: id, name
  - 子元素: -
- 行元素 「PropertyDes」 - 记录数 21
  - 属性: id, name
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「PropertyDes」: {"id": "1", "name": "普通"}
  - 「PropertyDes」: {"id": "2", "name": "火"}
  - 「PropertyDes」: {"id": "3", "name": "水"}
  - 「PropertyDes」: {"id": "4", "name": "电"}
  - 「PropertyDes」: {"id": "5", "name": "草"}

### spiritSkill_conf
- 行元素 「SpiritSkillDes」 - 记录数 4077
  - 属性: description, description2, id, name, property, src, catchRate, attackType, damageType, power, ppMax, speed, superFormID, superFormSrc
  - 子元素: -
- 行元素 「talentDes」 - 记录数 138
  - 属性: id, name, des
  - 子元素: -
- 行元素 「PropertyDes」 - 记录数 13
  - 属性: id, name
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「PropertyDes」: {"id": "1", "name": "睡眠"}
  - 「PropertyDes」: {"id": "2", "name": "麻醉"}
  - 「PropertyDes」: {"id": "3", "name": "烧伤"}
  - 「PropertyDes」: {"id": "4", "name": "冰冻"}
  - 「PropertyDes」: {"id": "5", "name": "中毒"}

### TaskList
- 行元素 「Task」 - 记录数 1725
  - 属性: id, name, uiVer, sceneID, sv, test
  - 子元素: accept, submit, Conditions, TFlow
    - 「accept」 的属性: goPos, sID, sv
    - 「submit」 的属性: goPos, sID, sv
    - 「Conditions」 的属性: update
    - 「TFlow」 的属性: -
- 脱敏样本(最多 5 条):
  - 「Task」: {"id": "15 ", "name": "我想成为商人", "accept": {"@attrs": {"goPos": "0|0", "sID": "134", "sv": "0"}}, "submit": {"@attrs": {"goPos": "445|595", "sID": "25", "sv": "1"}}, "Conditions": {"@attrs": {"update": "true"}, "Condition": [{"#text": "经常做记忆力大考验很能长智慧哦！", "@attrs": {"goPos": "0|0", "msg": "智慧条件达成", "s
  - 「Task」: {"id": "16 ", "name": "我想成为侦探", "submit": {"@attrs": {"goPos": "445|595", "sID": "29", "sv": "1"}}, "Conditions": {"@attrs": {"update": "true"}, "Condition": [{"#text": "时尚小裁缝能快速提高魅力哦！", "@attrs": {"msg": "魅力条件达成"}}, {"#text": "跳跳集市那里，罗伦斯背包里有不少咕噜茶呢！", "@attrs": {"msg": "咕噜茶条件达成"}}, {"#text": "找找侦探的大
  - 「Task」: {"id": "17 ", "name": "我想成为探险者", "submit": {"@attrs": {"goPos": "445|595", "sID": "32", "sv": "1"}}, "Conditions": {"@attrs": {"update": "true"}, "Condition": [{"#text": "经历洛克山营救和城堡守护能够让体能增长喔！", "@attrs": {"msg": "体能条件达成"}}, {"#text": "当小小代课老师智慧无穷！", "@attrs": {"msg": "智慧条件达成"}}, {"#text": "可能藏在某个地方
  - 「Task」: {"id": "18 ", "name": "我想成为骑士", "submit": {"@attrs": {"goPos": "445|595", "sID": "13", "sv": "0"}}, "Conditions": {"@attrs": {"update": "true"}, "Condition": [{"#text": "获得骑士的荣耀和马戏团的掌声都能增长体能哦！", "@attrs": {"msg": "体能条件达成"}}, {"#text": "跳跳集市那里，罗伦斯背包里有不少紫藤呢！", "@attrs": {"msg": "紫藤条件达成"}}, {"#text": "
  - 「Task」: {"id": "28 ", "name": "我想成为园艺师", "submit": {"@attrs": {"goPos": "445|595", "sID": "26", "sv": "0"}}, "Conditions": {"@attrs": {"update": "true"}, "Condition": [{"#text": "到宠物园献爱心的人最有魅力啦！", "@attrs": {"msg": "魅力条件达成"}}, {"#text": "跳跳集市那里，罗伦斯背包里有不少无忧草呢！", "@attrs": {"msg": "无忧草条件达成"}}, {"#text": "找找娃娃

### SpiritBooks
- 行元素 「SpiritBook」 - 记录数 42
  - 属性: hasCover, id, name, isNew, pageIdx
  - 子元素: templates, groups
    - 「templates」 的属性: -
    - 「groups」 的属性: -
- 行元素 「template」 - 记录数 2
  - 属性: id, pos, src, extend
  - 子元素: info, pager, detail, spirit, searchbar
    - 「info」 的属性: pos
    - 「pager」 的属性: pos
    - 「detail」 的属性: pos
    - 「spirit」 的属性: pos, type
    - 「searchbar」 的属性: pos
- 脱敏样本(最多 5 条):
  - 「template」: {"id": "1", "pos": "162,87", "src": "cls://BookBG1", "info": {"@attrs": {"pos": "7,-5"}}, "pager": {"@attrs": {"pos": "133,350"}}, "detail": {"@attrs": {"pos": "365,-53"}}, "spirit": [{"@attrs": {"pos": "25,55", "type": "icon"}}, {"@attrs": {"pos": "136,55", "type": "icon"}}, {"@attrs": {"pos": "248
  - 「template」: {"extend": "1", "id": "2", "searchbar": {"@attrs": {"pos": "220, 30"}}}
  - 「SpiritBook」: {"hasCover": "false", "id": "1", "name": "近期新宠", "templates": {"template": {"@attrs": {"extend": "1", "id": "1", "order": "hot|new", "src": "cls://BookBG3", "type": "common"}}}, "groups": {"group": {"@attrs": {"tmpl": "1"}, "spirit": [{"@attrs": {"id": "3451", "newed": "true"}}, {"@attrs": {"id": "3
  - 「SpiritBook」: {"id": "10", "name": "宠物大全", "templates": {"template": {"@attrs": {"extend": "2", "id": "1", "src": "cls://BookBG10", "type": "common"}}}, "groups": {"group": {"@attrs": {"tmpl": "1"}}}}
  - 「SpiritBook」: {"id": "11", "name": "外观大全", "templates": {"template": {"@attrs": {"extend": "1", "id": "1", "src": "cls://BookBG11", "type": "common"}}}, "groups": {"group": {"@attrs": {"tmpl": "1"}, "spirit": [{"@attrs": {"id": "132720"}}, {"@attrs": {"id": "132730"}}, {"@attrs": {"id": "129621"}}, {"@attrs": {"i

### spiritEquipment_conf
- 行元素 「EquipmentDes」 - 记录数 136
  - 属性: cdtLevel, getFrom, id, level, name, price1, price2, price3, price4, type
  - 子元素: -
- 行元素 「PropertyDes」 - 记录数 10
  - 属性: id, name
  - 子元素: -
- 脱敏样本(最多 5 条):
  - 「PropertyDes」: {"id": "1", "name": "物攻"}
  - 「PropertyDes」: {"id": "2", "name": "物防"}
  - 「PropertyDes」: {"id": "3", "name": "魔攻"}
  - 「PropertyDes」: {"id": "4", "name": "魔防"}
  - 「PropertyDes」: {"id": "5", "name": "速度"}

### DazzleDress
- 行元素 「item」 - 记录数 664
  - 属性: -
  - 子元素: id, name, type, score, recover, des, cost7, cost30, costforever, isset, isvip, outtime, intime
    - 「id」 的属性: -
    - 「name」 的属性: -
    - 「type」 的属性: -
    - 「score」 的属性: -
    - 「recover」 的属性: -
    - 「des」 的属性: -
    - 「cost7」 的属性: -
    - 「cost30」 的属性: -
    - 「costforever」 的属性: -
    - 「isset」 的属性: -
    - 「isvip」 的属性: -
    - 「outtime」 的属性: -
    - 「intime」 的属性: -
- 脱敏样本(最多 5 条):
  - 「item」: {"id": "2", "name": "默认短袖", "type": "7", "score": "1", "recover": "0", "des": "默认短袖", "cost7": "1", "cost30": "1", "costforever": "1", "isset": "0", "isvip": "0", "outtime": "0", "intime": "1459353600"}
  - 「item」: {"id": "3", "name": "默认短裤", "type": "8", "score": "1", "recover": "0", "des": "默认短裤", "cost7": "1", "cost30": "1", "costforever": "1", "isset": "0", "isvip": "0", "outtime": "0", "intime": "1459353600"}
  - 「item」: {"id": "4", "name": "默认表情", "type": "3", "score": "1", "recover": "0", "des": "默认表情", "cost7": "1", "cost30": "1", "costforever": "1", "isset": "0", "isvip": "0", "outtime": "0", "intime": "1459353600"}
  - 「item」: {"id": "5", "name": "皮肤-黄", "type": "6", "score": "1", "recover": "0", "des": "皮肤-黄", "cost7": "1", "cost30": "1", "costforever": "1", "isset": "0", "isvip": "0", "outtime": "0", "intime": "1459353600"}
  - 「item」: {"id": "6", "name": "皮肤-粉", "type": "6", "score": "1", "recover": "0", "des": "皮肤-粉", "cost7": "1", "cost30": "1", "costforever": "1", "isset": "0", "isvip": "0", "outtime": "0", "intime": "1459353600"}

### TaskGroup
- 行元素 「Story」 - 记录数 1380
  - 属性: id, isNew, name, newUntilTime, outline, subIDs, themeID, type, uiVer, script, preSID, customSctipt
  - 子元素: -
- 行元素 「Theme」 - 记录数 161
  - 属性: id, name
  - 子元素: -
- 行元素 「PromotionList」 - 记录数 1
  - 属性: -
  - 子元素: Promotion
    - 「Promotion」 的属性: id, name, type
- 脱敏样本(最多 5 条):
  - 「Story」: {"id": "5", "isNew": "false", "name": "拉尔夫母亲的礼物", "newUntilTime": "11/1/2012", "outline": "忙碌的商会会长拉尔夫总是没时间陪伴自己的母亲，心怀愧疚的他希望送一块地毯给母亲当礼物。可是他还是没时间亲手来做，只能由你帮忙，经过收集材料以及制作，最终成功做出了地毯，圆了拉尔夫的一个愿望！", "subIDs": "29,30,31,32", "themeID": "100", "type": "1", "uiVer": "1"}
  - 「Story」: {"id": "14", "name": "国家宝藏", "subIDs": "35,36,37,38", "type": "1"}
  - 「Story」: {"id": "15", "name": "不愿上学的小公主", "subIDs": "44,45,46,47,48", "type": "1"}
  - 「Story」: {"id": "16", "isNew": "false", "name": "成为公主的好朋友", "newUntilTime": "11/1/2012", "outline": "公主的项链丢了，通过线索我们发现了一个名叫小小生的小偷很有可能就是偷走项链的人，于是我们跟随小小生留下的线2014/9/26索找到了它，成功帮助公主拿回了项链，并且成为了好朋友！", "subIDs": "49,50,51,52,53", "themeID": "100", "type": "1", "uiVer": "1"}
  - 「Story」: {"id": "18", "isNew": "false", "name": "月光宝盒", "newUntilTime": "11/1/2012", "outline": "探险协会丢失了一件名为月光宝盒的古物，吉洛斯无法亲身前去，只能委托我去调查。现在唯一的线索是留在下水道里的一颗珠子，通过这颗珠子锁定了公主和莎莉，并且通过院长的回忆魔法球成功观察到了真相，追回了月光宝盒！", "subIDs": "59,60,61,62,63", "themeID": "100", "type": "1", "uiVer": "1"}
