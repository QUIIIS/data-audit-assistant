from typing import Dict, Optional
import json
import re
from datetime import datetime
from .volcengine_embedder import VolcengineEmbedding
from .vector_store import VectorStore
from .audit_agent import AuditAgent

class IntegratedAuditEngine:
    def __init__(self, config_path: str = "config/volcengine_config.yaml"):
        self.embedder = VolcengineEmbedding(config_path)
        self.vector_store = VectorStore(config_path)
        self.agent = AuditAgent(config_path)
        self.config = self._load_config(config_path)
        
        self._load_sensitive_keywords()
        
        print("🚀 审核系统初始化完成")
        stats = self.vector_store.get_stats()
        print(f"📚 向量数据库: {stats['total_cases']} 个案例")
        print(f"🔑 敏感关键词: {len(self.sensitive_keywords)} 个")
    
    def _load_config(self, config_path: str) -> Dict:
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    
    def _load_sensitive_keywords(self):
        """加载敏感词库"""
        self.sensitive_keywords = set()
        data_dir = "data/sensitive_words"
        
        if not os.path.exists(data_dir):
            return
        
        try:
            for filename in os.listdir(data_dir):
                if filename.endswith('.txt'):
                    filepath = os.path.join(data_dir, filename)
                    with open(filepath, 'r', encoding='utf-8') as f:
                        for line in f:
                            word = line.strip()
                            if word and len(word) > 0:
                                self.sensitive_keywords.add(word.lower())
        except Exception as e:
            print(f"⚠️ 加载敏感词库失败: {e}")
    def import_keywords_to_vectordb(self, max_per_category: int = 500) -> int:
        """
        将敏感词库导入向量数据库
        
        Args:
            max_per_category: 每个分类最多导入的词数
        
        Returns:
            成功导入总数
        """
        import time
        
        data_dir = "data/sensitive_words"
        if not os.path.exists(data_dir):
            print("❌ 敏感词库目录不存在")
            return 0
        
        print("\n📦 开始导入敏感词库到向量数据库...")
        print(f"   每个分类最多导入 {max_per_category} 个词\n")
        
        total_imported = 0
        
        for filename in sorted(os.listdir(data_dir)):
            if not filename.endswith('.txt'):
                continue
            
            category = filename.replace('.txt', '')
            filepath = os.path.join(data_dir, filename)
            
            keywords = []
            seen = set()
            with open(filepath, 'r', encoding='utf-8') as f:
                for line in f:
                    word = line.strip()
                    if word and len(word) >= 2 and word not in seen:
                        seen.add(word)
                        keywords.append(word)
            
            if len(keywords) > max_per_category:
                import random
                keywords = random.sample(keywords, max_per_category)
            
            if not keywords:
                continue
            
            print(f"   📂 {category}: {len(keywords)} 个词")
            
            batch = [(w, category) for w in keywords]
            count = self.vector_store.batch_import_keywords(batch, batch_size=20)
            total_imported += count
            
            time.sleep(0.5)
        
        print(f"\n✅ 导入完成！共导入 {total_imported} 个关键词到向量库")
        
        stats = self.vector_store.get_stats()
        print(f"📚 向量数据库: {stats['total_cases']} 个案例")
        
        return total_imported
    def audit(self, text: str) -> Dict:
        """
        三级审核流水线
        
        流程:
        ① 向量库快速拦截 (关键词 + 相似度)
        ② LLM深度分析
        ③ 人工审核兜底
        """
        start_time = datetime.now()
        
        result = {
            "input_content": text,
            "timestamp": start_time.isoformat(),
            "audit_pipeline": [],
            "final_action": "pass",
            "is_safe": True,
            "risk_score": 0.0,
            "confidence": 0.0,
            "details": {}
        }
        
        # ========== 第1级：向量库快速检测 ==========
        level1_result = self._level1_vector_check(text)
        result["audit_pipeline"].append({
            "level": 1,
            "name": "向量库快速检测",
            "result": level1_result
        })
        
        if level1_result["action"] == "block":
            result["final_action"] = "block"
            result["is_safe"] = False
            result["risk_score"] = level1_result["risk_score"]
            result["confidence"] = level1_result["confidence"]
            result["details"]["vector_block"] = level1_result
            result["processing_time"] = (datetime.now() - start_time).total_seconds()
            return result
        
        # ========== 第2级：LLM深度分析 ==========
        level2_result = self._level2_llm_analysis(text, level1_result)
        result["audit_pipeline"].append({
            "level": 2,
            "name": "LLM深度分析",
            "result": level2_result
        })
        
        if level2_result["action"] in ["block", "pass"]:
            result["final_action"] = level2_result["action"]
            result["is_safe"] = level2_result["action"] == "pass"
            result["risk_score"] = level2_result["risk_score"]
            result["confidence"] = level2_result["confidence"]
            result["details"]["llm_decision"] = level2_result
            result["processing_time"] = (datetime.now() - start_time).total_seconds()
            return result
        
        # ========== 第3级：人工审核兜底 ==========
        level3_result = self._level3_human_review(text, level1_result, level2_result)
        result["audit_pipeline"].append({
            "level": 3,
            "name": "人工审核建议",
            "result": level3_result
        })
        
        result["final_action"] = "review"
        result["is_safe"] = None
        result["risk_score"] = level3_result["risk_score"]
        result["confidence"] = level3_result["confidence"]
        result["details"]["human_review"] = level3_result
        result["processing_time"] = (datetime.now() - start_time).total_seconds()
        
        return result
    def audit_image(self, image_path: str) -> Dict:
        """
        图片审核（纯LLM模式，无向量数据库）
        """
        start_time = datetime.now()
        clean_path = image_path.strip('"').strip("'")

        result = {
            "input_type": "image",
            "input_path": clean_path,
            "timestamp": start_time.isoformat(),
            "audit_pipeline": [],
            "final_action": "review",
            "is_safe": None,
            "risk_score": 0.5,
            "confidence": 0.0,
            "details": {}
        }

        level1_result = self._level1_image_llm(clean_path)
        result["audit_pipeline"].append({
            "level": 1, "name": "LLM视觉理解", "result": level1_result
        })

        action = level1_result.get("action", "review")
        if action in ["block", "pass"]:
            result["final_action"] = action
            result["is_safe"] = action == "pass"
            result["risk_score"] = level1_result.get("risk_score", 0.5)
            result["confidence"] = level1_result.get("confidence", 0.5)
            result["details"]["llm_decision"] = level1_result
            result["processing_time"] = (datetime.now() - start_time).total_seconds()
            return result

        level2_result = self._level2_image_review(clean_path, level1_result)
        result["audit_pipeline"].append({
            "level": 2, "name": "人工审核兜底", "result": level2_result
        })
        result["final_action"] = "review"
        result["is_safe"] = None
        result["risk_score"] = level2_result.get("risk_score", 0.5)
        result["confidence"] = level2_result.get("confidence", 0.3)
        result["details"]["human_review"] = level2_result
        result["processing_time"] = (datetime.now() - start_time).total_seconds()
        return result

    def _level1_image_llm(self, image_path: str) -> Dict:
        max_retries = 2
        for attempt in range(max_retries + 1):
            try:
                if attempt > 0:
                    print(f"   🔄 LLM重试第{attempt}次...")
                agent_result = self.agent.audit_image(image_path, vector_result=None)
                is_safe = agent_result.get("is_safe", True)
                risk_score = agent_result.get("risk_score", 0.5)
                action = agent_result.get("action", "review")
                category = agent_result.get("category", [])
                reasoning = agent_result.get("reasoning", "")
                if agent_result.get("error") or "异常" in reasoning:
                    continue
                confidence = self._calculate_llm_confidence(is_safe, risk_score, action, category, reasoning)
                if confidence >= 0.75:
                    if not is_safe or action == "block":
                        return {"action": "block", "risk_score": max(risk_score, 0.7), "confidence": confidence,
                                "reason": f"LLM高置信度违规({confidence:.2f})", "llm_response": agent_result,
                                "parsed": {"category": category, "reasoning": reasoning, "is_violation": not is_safe}}
                    else:
                        return {"action": "pass", "risk_score": min(risk_score, 0.3), "confidence": confidence,
                                "reason": f"LLM高置信度安全({confidence:.2f})", "llm_response": agent_result,
                                "parsed": {"category": category, "reasoning": reasoning, "is_violation": not is_safe}}
                else:
                    return {"action": "review", "risk_score": risk_score, "confidence": confidence,
                            "reason": f"LLM低置信度({confidence:.2f})，需人工复核", "llm_response": agent_result,
                            "parsed": {"category": category, "reasoning": reasoning, "is_violation": not is_safe}}
            except Exception as e:
                if attempt < max_retries:
                    import time
                    time.sleep(1 * (attempt + 1))
                    continue
                else:
                    return {"action": "review", "risk_score": 0.5, "confidence": 0.2,
                            "reason": f"图片LLM不可用({str(e)[:80]})，必须人工审核",
                            "llm_response": None, "parsed": {"category": ["LLM不可用"], "reasoning": str(e), "is_violation": None}}
        return {"action": "review", "risk_score": 0.5, "confidence": 0.2, "reason": "未知错误",
                "llm_response": None, "parsed": {"category": ["未知"], "reasoning": "", "is_violation": None}}

    def _level2_image_review(self, image_path: str, llm_result: Dict) -> Dict:
        return {
            "recommendation": "human_review",
            "risk_score": llm_result.get("risk_score", 0.5),
            "confidence": 0.3,
            "reason": f"图片LLM无法确定，需人工查看原图",
            "context": {
                "image_path": image_path,
                "llm_category": llm_result.get("parsed", {}).get("category"),
                "llm_reasoning": llm_result.get("parsed", {}).get("reasoning", "")[:300],
                "llm_confidence": llm_result.get("confidence", 0)
            }
        }
    def _level1_vector_check(self, text: str) -> Dict:
        """
        第1级：向量库快速检测（只做标记，不拦截）
        
        检测方式：
        1. 关键词精确匹配 → 标记可疑
        2. 向量相似度匹配 → 标记可疑
        
        最终判决交给 LLM
        """
        result = {
            "keyword_hits": [],
            "vector_similarity": 0.0,
            "matched_cases": [],
            "action": "pass",
            "risk_score": 0.0,
            "confidence": 0.0,
            "reason": ""
        }
        
        text_lower = text.lower()
        
        # 1. 关键词检测 → 标记为可疑（不拦截）
        keyword_hits = []
        for keyword in self.sensitive_keywords:
            if keyword in text_lower:
                keyword_hits.append(keyword)
                result["keyword_hits"].append(keyword)
        
        if len(keyword_hits) > 0:
            result["action"] = "review"           # ← 改：只标记，不拦截
            result["risk_score"] = min(0.4 + len(keyword_hits) * 0.08, 0.7)
            result["confidence"] = 0.6             # ← 改：降低置信度，表示不确定
            result["reason"] = f"命中{len(keyword_hits)}个敏感关键词: {', '.join(keyword_hits[:5])}，需LLM确认"
            
        # 2. 向量相似度检测 → 标记为可疑（不拦截）
        try:
            vector_result = self.vector_store.check_text_risk(text, threshold=0.4)
            
            result["vector_similarity"] = vector_result.get("max_similarity", 0)
            result["matched_cases"] = vector_result.get("similar_cases", [])
            if not vector_result.get("is_safe", True) and vector_result.get("max_similarity", 0) >= 0.3:
                matched_count = len(result["matched_cases"])
                sim = vector_result.get("max_similarity", 0)

                # 高相似度(≥0.65) → 直接拦截，不经过LLM
                if sim >= 0.65:
                    result["action"] = "block"
                    result["risk_score"] = min(sim * 1.15, 1.0)
                    result["confidence"] = 0.92
                    result["reason"] = f"高相似度违规({sim:.4f})，匹配{matched_count}个敏感案例，直接拦截"
                    return result
                
                # 中低相似度 → 标记为可疑，交LLM确认
                result["action"] = "review"

                if sim >= 0.5:
                    result["risk_score"] = min(sim * 1.2, 0.9)
                    result["confidence"] = 0.6
                    result["reason"] = f"中高相似度({sim:.4f})，匹配{matched_count}个敏感案例，需LLM确认"
                    # ← 改：降低置信度
                    result["reason"] = f"高相似度({sim:.4f})，匹配{matched_count}个敏感案例，需LLM确认"
                elif sim >= 0.45:
                    result["risk_score"] = min(sim * 1.2, 0.9)
                    result["confidence"] = 0.6
                    result["reason"] = f"中高相似度({sim:.4f})，匹配{matched_count}个敏感案例，需LLM确认"
                else:
                    result["risk_score"] = min(sim * 1.3 + 0.15, 0.85)
                    result["confidence"] = 0.5
                    result["reason"] = f"相似度{sim:.4f}命中敏感案例库，需LLM确认"
                    
        except Exception as e:
            result["reason"] = f"向量检测异常: {str(e)[:100]}"
        
        return result
    
    def _level2_llm_analysis(self, text: str, level1_result: Dict) -> Dict:
        """
        第2级：LLM深度分析
        当向量库未明确拦截时调用
        """
        result = {
            "llm_response": None,
            "parsed_result": {},
            "action": "review",
            "risk_score": 0.5,
            "confidence": 0.0,
            "reason": ""
        }
        
        max_retries = 2
        agent_result = None
        
        for attempt in range(max_retries + 1):
            try:
                if attempt > 0:
                    print(f"   🔄 LLM重试第{attempt}次...")
                vector_context = ""
                if level1_result.get("action") == "review":
                    sim = level1_result.get("vector_similarity", 0)
                    keywords = level1_result.get("keyword_hits", [])
                    cases_count = len(level1_result.get("matched_cases", []))
                    hints = []
                    if sim >= 0.3:
                        hints.append(f"向量库预警: 与{cases_count}个敏感案例相似(最高{sim:.2f})")
                    if keywords:
                        hints.append(f"命中关键词: {', '.join(keywords[:5])}")
    
                    if hints:
                        vector_context = "\n⚠️ 第1级向量库检测结果: " + "; ".join(hints)
                agent_result = self.agent.audit_text(text, extra_context=vector_context)
                break
                
            except Exception as e:
                if attempt < max_retries:
                    import time
                    time.sleep(1 * (attempt + 1))  # 递增等待时间
                    continue
                else:
                    # 所有重试都失败，使用降级策略
                    return self._llm_fallback(text, level1_result, str(e))
        
        if agent_result is None:
            return self._llm_fallback(text, level1_result, "未知错误")
        
        result["llm_response"] = agent_result
        
        raw = agent_result.get("reasoning", "")
        parsed = {}
        
        try:
            if isinstance(raw, str) and raw.startswith("{"):
                import json
                parsed = json.loads(raw)
        except:
            pass
        
        is_violation = parsed.get("是否违规", not agent_result.get("is_safe", True))
        cat = parsed.get("违规类型") or agent_result.get("category", [])
        reason_text = parsed.get("判定说明") or raw
        
        result["parsed_result"] = {
            "category": cat if isinstance(cat, list) else [cat],
            "reasoning": reason_text,
            "is_violation": is_violation,
            "raw_response": parsed
        }
        
        is_safe = not is_violation
        
        if is_safe:
            action = "pass"
            risk_score = 0.15
        else:
            action = "block"
            risk_score = 0.85
            
        category = result["parsed_result"]["category"]
        reasoning = result["parsed_result"]["reasoning"]
        
        # 检查是否是错误响应（如连接失败等）
        if agent_result.get("error") or "异常" in reasoning or "失败" in str(category):
            return self._llm_fallback(text, level1_result, f"LLM返回错误: {reasoning[:100]}")
        
        # 判断LLM的置信度
        confidence = self._calculate_llm_confidence(is_safe, risk_score, action, category, reasoning)
        result["confidence"] = confidence
        
        # 高置信度 → 直接决策
        if confidence >= 0.55:
            if not is_safe or action == "block":
                result["action"] = "block"
                result["risk_score"] = max(risk_score, 0.7)
                result["reason"] = f"LLM高置信度违规 ({confidence:.2f}): {', '.join(category) if isinstance(category, list) else category}"
            else:
                result["action"] = "pass"
                result["risk_score"] = min(risk_score, 0.3)
                result["reason"] = f"LLM高置信度安全 ({confidence:.2f})"
        else:
            # 低置信度 → 转人工
            result["action"] = "review"
            result["risk_score"] = risk_score
            result["reason"] = f"LLM低置信度 ({confidence:.2f})，需要人工复核"
        
        return result
    
    def _llm_fallback(self, text: str, level1_result: Dict, error_msg: str) -> Dict:
        """LLM失败时的降级策略"""
        vector_sim = level1_result.get("vector_similarity", 0)
        keyword_hits = level1_result.get("keyword_hits", [])
        
        result = {
            "llm_response": None,
            "parsed_result": {"category": ["LLM不可用"], "reasoning": error_msg, "is_violation": None},
            "action": "review",
            "risk_score": 0.5,
            "confidence": 0.3,
            "reason": ""
        }
        
        # 基于向量结果做降级判断
        if vector_sim >= 0.4:
            # 中高相似度：保守处理，建议拦截或人工
            result["action"] = "block" if vector_sim >= 0.45 else "review"
            result["risk_score"] = min(vector_sim * 1.3, 0.9)
            result["confidence"] = 0.6
            result["reason"] = f"LLM服务不可用，但向量相似度较高({vector_sim:.4f})，{'建议拦截' if vector_sim >= 0.45 else '建议人工复核'}"
        elif len(keyword_hits) > 0:
            # 命中关键词
            result["action"] = "block"
            result["risk_score"] = 0.7
            result["confidence"] = 0.8
            result["reason"] = f"LLM不可用，但命中关键词: {', '.join(keyword_hits[:5])}，建议拦截"
        elif vector_sim >= 0.25:
            # 低相似度：转人工
            result["action"] = "review"
            result["risk_score"] = vector_sim * 0.8 + 0.2
            result["confidence"] = 0.4
            result["reason"] = f"LLM不可用({error_msg[:50]})，向量相似度{vector_sim:.4f}，需人工复核"
        else:
            # 完全无风险信号：保守放行
            result["action"] = "pass"
            result["risk_score"] = 0.15
            result["confidence"] = 0.5
            result["reason"] = f"LLM不可用，但向量库和关键词均未检出风险，暂且放行"
        
        return result
    
    def _calculate_llm_confidence(self, is_safe: bool, risk_score: float, 
                                   action: str, category: list, reasoning: str) -> float:
        """计算LLM判断的置信度"""
        confidence = 0.5  # 基础置信度
        if action in ["block", "pass"]:
            confidence += 0.25
        # 风险分极端值 → 高置信度
        if risk_score >= 0.8 or risk_score <= 0.2:
            confidence += 0.2
        
        # 有明确的分类信息
        if category and len(category) > 0:
            cat_text = " ".join(category) if isinstance(category, list) else str(category)
            if any(kw in cat_text for kw in ["暴力威胁", "色情", "政治敏感", "恐怖主义", "诈骗"]):
                confidence += 0.15
            elif any(kw in cat_text for kw in ["正常", "安全", "合规"]):
                confidence += 0.15
            else:
                confidence -= 0.1  # 分类模糊
        
        # 推理文本质量
        if reasoning:
            if len(reasoning) > 100:
                confidence += 0.05  # 推理详细
            
            # 推理中包含确定性词汇
            certain_words = ["明确", "确定", "显然", "无疑", "严重", "明显"]
            uncertain_words = ["可能", "也许", "不确定", "疑似", "潜在", "模糊"]
            
            certain_count = sum(1 for w in certain_words if w in reasoning)
            uncertain_count = sum(1 for w in uncertain_words if w in reasoning)
            
            confidence += certain_count * 0.03
            confidence -= uncertain_count * 0.05
        
        # 动作一致性检查
        if (not is_safe and action in ["block", "review"]) or (is_safe and action == "pass"):
            confidence += 0.1
        else:
            confidence -= 0.15  # 矛盾
        
        return max(0.0, min(1.0, confidence))
    
    def _level3_human_review(self, text: str, level1_result: Dict, 
                              level2_result: Dict) -> Dict:
        """
        第3级：人工审核建议
        当LLM无法确定时触发
        """
        result = {
            "recommendation": "human_review",
            "risk_score": 0.5,
            "confidence": 0.3,
            "reason": "",
            "context_for_reviewer": {}
        }
        
        avg_risk = (level1_result.get("risk_score", 0) + 
                   level2_result.get("risk_score", 0)) / 2
        result["risk_score"] = avg_risk
        
        reasons = []
        
        if level1_result.get("vector_similarity", 0) > 0.3:
            reasons.append(f"向量相似度{level1_result['vector_similarity']:.3f}")
        
        if level2_result.get("parsed_result", {}).get("reasoning"):
            reasoning = level2_result["parsed_result"]["reasoning"][:200]
            reasons.append(f"LLM推理: {reasoning}")
        
        if level2_result.get("parsed_result", {}).get("category"):
            cat = level2_result["parsed_result"]["category"]
            if isinstance(cat, list):
                cat = ", ".join(cat)
            reasons.append(f"可能的分类: {cat}")
        
        result["reason"] = "; ".join(reasons) if reasons else "需要人工综合判断"
        
        result["context_for_reviewer"] = {
            "original_text": text[:500],
            "vector_check": {
                "similarity": level1_result.get("vector_similarity", 0),
                "keyword_hits": level1_result.get("keyword_hits", [])[:10]
            },
            "llm_analysis": {
                "category": level2_result.get("parsed_result", {}).get("category"),
                "reasoning_summary": level2_result.get("parsed_result", {}).get("reasoning", "")[:300],
                "confidence": level2_result.get("confidence", 0)
            }
        }
        
        return result
    
    def format_report(self, result: Dict) -> str:
        """格式化审核报告"""
        lines = ["\n" + "=" * 60]
        lines.append("审核报告")
        lines.append("=" * 60)
        lines.append(f"时间: {result.get('timestamp', 'N/A')}")
        lines.append(f"耗时: {result.get('processing_time', 0):.1f}s")
        
        is_safe = result.get('is_safe')
        action = result.get('final_action', 'pass')
        risk = result.get('risk_score', 0)
        confidence = result.get('confidence', 0)
        
        action_text = {"pass": "安全放行", "review": "转人工复核", "block": "违规拦截"}
        
        if action == "pass":
            status = "✅ 安全"
        elif action == "block":
            status = "🔴 违规"
        else:
            status = "🟡 待复核"
        
        lines.append(f"\n{'─' * 60}")
        lines.append(f"结果: {status}")
        lines.append(f"风险分: {risk:.2f}  置信度: {confidence:.2f}")
        
        input_type = result.get("input_type", "text")
        
        for pipeline_step in result.get("audit_pipeline", []):
            level = pipeline_step["level"]
            name = pipeline_step["name"]
            step_result = pipeline_step["result"]
            
            lines.append(f"\n{'─' * 60}")
            lines.append(f"L{level}: {name}")
            
            if input_type == "image":
                self._format_image_step(lines, level, step_result)
            else:
                if level == 1:
                    self._format_level1_report(lines, step_result)
                elif level == 2:
                    self._format_level2_report(lines, step_result)
                elif level == 3:
                    self._format_level3_report(lines, step_result)
        
        lines.append("\n" + "=" * 60)
        return "\n".join(lines)
    
    def _format_level1_report(self, lines: list, result: Dict):
        action = result.get("action", "pass")
        
        if action == "block":
            lines.append(f"   结果: 🔴 直接拦截")
            lines.append(f"   原因: {result.get('reason', '')}")
            
            if result.get("keyword_hits"):
                lines.append(f"   关键词: {', '.join(result['keyword_hits'][:8])}")
            
            if result.get("matched_cases"):
                lines.append(f"   匹配案例: {len(result['matched_cases'])}个")
                for i, case in enumerate(result["matched_cases"][:3], 1):
                    lines.append(f"     {i}. {case.get('content', 'N/A')[:30]} (相似度:{case.get('similarity', 0):.2f})")
        else:
            lines.append(f"   结果: ✅ 未拦截")
            if result.get("vector_similarity", 0) > 0:
                lines.append(f"   最高相似度: {result['vector_similarity']:.4f}")
            lines.append(f"   {result.get('reason', '')}")
    
    def _format_level2_report(self, lines: list, result: Dict):
        action = result.get("action", "review")
        
        if action == "block":
            lines.append(f"   结果: 🔴 判定违规")
        elif action == "pass":
            lines.append(f"   结果: ✅ 判定安全")
        else:
            lines.append(f"   结果: 🟡 不确定，转人工")
        
        parsed = result.get("parsed_result", {})
        
        if parsed.get("category"):
            cat = parsed["category"]
            if isinstance(cat, list):
                cat = ", ".join(cat)
            lines.append(f"   分类: {cat}")
        
        if parsed.get("reasoning"):
            lines.append(f"   推理: {parsed['reasoning'][:200]}")
        
        lines.append(f"   置信度: {result.get('confidence', 0):.2f}")
    
    def _format_level3_report(self, lines: list, result: Dict):
        lines.append(f"   结果: 🟡 建议人工复核")
        lines.append(f"   原因: {result.get('reason', '')}")
        
        context = result.get("context_for_reviewer", {})
        
        if context.get("vector_check", {}).get("keyword_hits"):
            keywords = context["vector_check"]["keyword_hits"]
            lines.append(f"   关键词: {', '.join(keywords[:5])}")
        
        if context.get("llm_analysis", {}).get("category"):
            cat = context["llm_analysis"]["category"]
            if isinstance(cat, list):
                cat = ", ".join(cat)
            lines.append(f"   LLM分类: {cat}")
    
    def _format_image_step(self, lines: list, level: int, step_result: Dict):
        action = step_result.get("action", "review")
        reason = step_result.get("reason", "")
        conf = step_result.get("confidence", 0)
        parsed = step_result.get("parsed", {})

        if level == 1:
            if action == "block":
                icon, text = "🔴", "判定违规"
            elif action == "pass":
                icon, text = "✅", "判定安全"
            else:
                icon, text = "🟡", "不确定"

            lines.append(f"   结果: {icon} {text}")
            cat = parsed.get('category', [])
            cat_str = ', '.join(cat) if isinstance(cat, list) else str(cat)
            lines.append(f"   分类: {cat_str}")
            lines.append(f"   推理: {parsed.get('reasoning', 'N/A')[:200]}")
            lines.append(f"   置信度: {conf:.2f}")

        elif level == 2:
            lines.append(f"   结果: 🟡 建议人工复核")
            lines.append(f"   原因: {reason}")
            ctx = step_result.get("context", {})
            lines.append(f"   LLM分类: {ctx.get('llm_category', 'N/A')}")
            lines.append(f"   图片路径: {ctx.get('image_path', 'N/A')}")
def create_integrated_engine():
    return IntegratedAuditEngine()

import os