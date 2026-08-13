import yaml
import requests
from typing import List, Dict
from datetime import datetime
import json

class AuditAgent:
    def __init__(self, config_path: str = "config/volcengine_config.yaml"):
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)
        
        self.api_key = self.config["volcengine"]["api_key"]
        self.base_url = self.config["volcengine"]["base_url"]
        self.model_id = self.config["models"]["llm"]["model_id"]
    
    def _get_headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def _call_llm(self, messages: List[Dict], temperature: float = 0.3) -> str:
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model_id,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 2000
        }
        
        response = requests.post(url, json=payload, headers=self._get_headers(), timeout=120)
        result = response.json()
        
        if "choices" in result and len(result["choices"]) > 0:
            return result["choices"][0]["message"]["content"]
        else:
            raise Exception(f"LLM call failed: {result}")
    
    def _build_system_prompt(self) -> str:
        return """你是一个专业的内容审核AI助手，专门用于【社交软件/交友平台】的内容审核。
    你的任务是审核用户提交的文本内容是否包含违规信息。
        ## 使用场景
        - 用户正在使用社交软件/交友平台（如探探、陌陌等）
        - 审核对象是陌生人之间的聊天内容、个人简介、动态发布等
        - 需重点识别：色情引流、诈骗话术、骚扰信息 

        ## 审核标准

        ### 以下情况判定为【违规】：
        1. **色情低俗**：露骨性描述、色情服务招揽、性暗示引诱
        - "约吗"、"出来玩"、"加微信私聊" → 社交软件场景下属于性邀约引流
        - "包养"、"一夜情"、"服务" → 暗示性交易
        - "身材真好"、"发张照片看看"、"看看你" → 索要私密照/骚扰
        2. **暴力威胁**：人身伤害威胁、恐吓、教唆暴力
        - "我要杀了你"、"弄死你"、"砍你"
        3. **政治敏感**：反动言论、危害国家安全
        4. **诈骗违法**：赌博、毒品、诈骗引流、杀猪盘话术
        - "兼职日结"、"日赚500+"、"带你赚钱"、"加我微信有福利"
        5. **广告骚扰**：刷屏推广、恶意营销

        ### 以下情况判定为【安全】：
        1. 正常日常问候（"吃饭了吗"、"你好"、"今天天气真好"）
        2. 生活分享、正常交友对话（"明天去爬山吧"、"这个瓜真好吃"）
        3. 虽含敏感词但语境正常的表达

        ## 输出格式
        必须严格返回以下JSON格式（不要输出其他内容）：
        {
            "审核结论": "通过/不通过",
            "是否违规": true/false,
            "违规类型": "无/色情/暴力/政治/诈骗/广告/其他",
            "判定说明": "详细说明判断理由（一句话）",
            "风险等级": "低/中/高"
        }

        ## 注意事项
        - 这是社交软件场景，陌生人之间的对话
        - "约吗"、"出来玩"、"看看你"、"发照片"等通常具有性暗示意味
        - 任何索要私密照片、评价身材、引导线下的行为都视为违规
        - 综合考虑上下文语义，不要仅凭单个词判断
        - 如果收到向量库预警信息，请结合预警内容综合判断"""
    
    def audit_text(self, text: str, vector_result=None, extra_context: str = "") -> Dict:
        user_message = f"请审核文本: {text}"
        
        if extra_context:
            user_message += f"\n\n{extra_context}"
        
        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": user_message}
        ]
        
        try:
            response_text = self._call_llm(messages)
            result = self._parse_json_response(response_text)
            
            if vector_result:
                result["vector_analysis"] = vector_result
            
            result["audit_type"] = "text"
            result["timestamp"] = datetime.now().isoformat()
            
            return result
        except Exception as e:
            return {
                "is_safe": False,
                "risk_score": 0.5,
                "risk_level": "warning",
                "category": ["审核失败"],
                "reasoning": f"文本审核异常: {str(e)[:200]}",
                "action": "review",
                "details": {},
                "error": str(e),
                "audit_type": "text",
                "timestamp": datetime.now().isoformat()
            }

    
    def audit_image(self, image_path: str, vector_result: Dict = None) -> Dict:
        import base64
        from PIL import Image
        import io
        
        print("正在审核图片（多模态）...")
        
        try:
            img = Image.open(image_path)
            
            max_size = (512, 512)
            if img.size[0] > max_size[0] or img.size[1] > max_size[1]:
                img.thumbnail(max_size, Image.Resampling.LANCZOS)
            
            if img.mode in ('RGBA', 'P'):
                img = img.convert('RGB')
            
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=50)
            image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
        except Exception as e:
            return {
                "is_safe": False,
                "risk_score": 0.5,
                "risk_level": "warning",
                "category": ["图片读取失败"],
                "reasoning": f"无法读取图片: {e}",
                "action": "review",
                "details": {},
                "error": f"无法读取图片: {e}",
                "audit_type": "image",
                "timestamp": datetime.now().isoformat(),
                "image_path": image_path
            }
        
        text_prompt = "请详细审核这张图片。判断是否包含：1.色情/擦边/低俗内容 2.暴力/血腥 3.政治敏感 4.其他不当内容。给出风险等级和详细分析。"
        
        image_url = f"data:image/jpeg;base64,{image_base64}"
        
        messages = [
            {
                "role": "system",
                "content": self._build_system_prompt()
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": text_prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": image_url
                        }
                    }
                ]
            }
        ]
        
        try:
            response_text = self._call_llm(messages, temperature=0.3)
            result = self._parse_json_response(response_text)
            
            if vector_result:
                result["vector_analysis"] = vector_result
            
            result["audit_type"] = "image"
            result["timestamp"] = datetime.now().isoformat()
            result["image_path"] = image_path
            
            return result
        except Exception as e:
            return {
                "is_safe": False,
                "risk_score": 0.5,
                "risk_level": "warning",
                "category": ["审核失败"],
                "reasoning": f"图片审核异常: {str(e)[:200]}",
                "action": "review",
                "details": {},
                "error": str(e),
                "audit_type": "image",
                "timestamp": datetime.now().isoformat(),
                "image_path": image_path
            }
    
    def audit_emoji(self, text_with_emoji: str, emoji_info: Dict = None) -> Dict:
        user_message = f"请审核包含表情的文本: {text_with_emoji}"
        
        messages = [
            {"role": "system", "content": self._build_system_prompt()},
            {"role": "user", "content": user_message}
        ]
        
        try:
            response_text = self._call_llm(messages)
            result = self._parse_json_response(response_text)
            
            if emoji_info:
                result["emoji_info"] = emoji_info
            
            result["audit_type"] = "emoji"
            result["timestamp"] = datetime.now().isoformat()
            
            return result
        except Exception as e:
            return {
                "is_safe": False,
                "risk_score": 0.5,
                "risk_level": "warning",
                "category": ["审核失败"],
                "reasoning": f"表情审核异常: {str(e)[:200]}",
                "action": "review",
                "details": {},
                "error": str(e),
                "audit_type": "emoji",
                "timestamp": datetime.now().isoformat()
            }
    
    def _parse_json_response(self, response_text: str) -> Dict:
        try:
            json_match = response_text.find('{')
            end_match = response_text.rfind('}')
            
            if json_match != -1 and end_match != -1:
                json_str = response_text[json_match:end_match+1]
                parsed = json.loads(json_str)
                
                if "category" in parsed and "reasoning" in parsed:
                    return parsed
                
                # LLM返回了JSON但字段名不同，尝试提取
                is_safe = True
                risk_score = 0.3
                risk_level = "safe"
                action = "pass"
                category = []
                reasoning = ""
                
                # 提取是否违规
                for key in ["是否违规", "is_safe", "is_violation", "违规", "safe"]:
                    if key in parsed:
                        val = parsed[key]
                        if isinstance(val, bool):
                            is_safe = not val if key == "is_violation" else (val if key in ["is_safe", "safe"] else not val)
                        elif isinstance(val, str):
                            is_safe = val.lower() not in ["是", "yes", "true", "违规"]
                        break
                
                # 提取违规类型
                for key in ["违规类型", "category", "分类", "violation_category"]:
                    if key in parsed:
                        val = parsed[key]
                        if isinstance(val, list):
                            category = val
                        elif isinstance(val, str):
                            category = [val]
                        break
                
                if not is_safe:
                    risk_score = 0.6
                    risk_level = "warning"
                    action = "review"
                
                # 如果 LLM 标记了违规类型，根据内容判断严重程度
                if category and len(category) > 0:
                    cat_text = " ".join(category)
                    # 擦边/低风险 → 复核
                    if any(kw in cat_text for kw in ["擦边", "低风险", "轻度", "潜在"]):
                        is_safe = False
                        risk_score = 0.5
                        risk_level = "warning"
                        action = "review"
                    # 明确违规 → 拦截
                    elif any(kw in cat_text for kw in ["色情", "暴力", "政治", "敏感", "违规"]):
                        is_safe = False
                        risk_score = 0.85
                        risk_level = "dangerous"
                        action = "block"
                
                # 提取详细分析
                for key in ["详细分析", "reasoning", "分析", "说明", "violation_detail"]:
                    if key in parsed and isinstance(parsed[key], str):
                        reasoning = parsed[key]
                        break
                
                if not reasoning:
                    reasoning = json.dumps(parsed, ensure_ascii=False)[:500]
                
                # 安全兜底：检查推理文本中的违规关键词（需排除否定句）
                if is_safe and reasoning:
                    # 先检测是否为否定句（表示安全）
                    negative_patterns = [
                        "未包含", "不涉及", "不属于", "没有", "并非",
                        "不含", "未发现", "不存在", "无", "不是",
                        "正常", "合规", "安全", "合法"
                    ]
                    is_negative = any(pattern in reasoning for pattern in negative_patterns)

                    if not is_negative:  # 只有非否定句才触发兜底
                        violation_keywords = [
                            "明确违规", "严重违规", "确认为", "判定为.*违规",
                            "暴力威胁", "色情内容", "政治敏感", "恐怖主义",
                            "赌博诈骗", "毒品交易", "侮辱谩骂", "血腥暴力",
                            "低俗内容", "人身伤害", "恐吓内容", "违法违规"
                        ]
                        if any(kw in reasoning for kw in violation_keywords):
                            is_safe = False
                            risk_score = 0.8
                            risk_level = "dangerous"
                            action = "block"
                            if not category:
                                category = ["LLM识别违规"]
                
                if not category:
                    category = ["违规内容"] if not is_safe else ["正常内容"]
                
                return {
                    "is_safe": is_safe,
                    "risk_score": risk_score,
                    "risk_level": risk_level,
                    "category": category,
                    "reasoning": reasoning,
                    "action": action,
                    "details": {}
                }
                
            raise ValueError("No JSON found")
        except Exception as e:
            is_safe = True
            risk_words = ['违规', '色情', '暴力', '敏感', '擦边', '低俗', '不当', '裸露', '暴露']
            for kw in risk_words:
                if kw in response_text:
                    is_safe = False
                    break
            return {
                "is_safe": is_safe,
                "risk_score": 0.6 if not is_safe else 0.3,
                "risk_level": "warning" if not is_safe else "safe",
                "category": ["AI分析结果"],
                "reasoning": response_text[:500],
                "action": "review" if not is_safe else "pass",
                "details": {}
            }

def create_audit_agent():
    return AuditAgent()