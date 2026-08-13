import chromadb
import yaml
import os
from typing import List, Dict, Optional, Tuple
from .volcengine_embedder import VolcengineEmbedding

class VectorStore:
    def __init__(self, config_path: str = "config/volcengine_config.yaml"):
        self.config = self._load_config(config_path)
        self.embedder = VolcengineEmbedding(config_path)
        
        persist_dir = self.config["vector_store"]["persist_directory"]
        collection_name = self.config["vector_store"]["collection_name"]
        
        os.makedirs(persist_dir, exist_ok=True)
        
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
    
    def _load_config(self, config_path: str) -> Dict:
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    
    def add_sensitive_case(self, content: str, case_type: str, metadata: Dict = None):
        vector = self.embedder.embed_text(content)
        
        if metadata is None:
            metadata = {}
        
        metadata.update({
            "type": case_type,
            "content_preview": content[:100]
        })
        
        self.collection.add(
            embeddings=[vector],
            documents=[content],
            metadatas=[metadata],
            ids=[f"{case_type}_{hash(content)}"]
        )
        
        print(f"✅ 已添加敏感案例: {case_type} - {content[:30]}...")
    
    def add_sensitive_image(self, image_path: str, label: str, metadata: Dict = None):
        vector = self.embedder.embed_image(image_path)
        
        if metadata is None:
            metadata = {}
        
        metadata.update({
            "type": "image",
            "label": label,
            "source_path": image_path
        })
        
        self.collection.add(
            embeddings=[vector],
            documents=[f"IMAGE:{image_path}"],
            metadatas=[metadata],
            ids=[f"image_{hash(image_path)}"]
        )
        
        print(f"✅ 已添加违规图片: {image_path}")
    def batch_import_keywords(self, keywords: list, batch_size: int = 10) -> int:
        import time
        import hashlib
        
        existing_ids = set(self.collection.get()["ids"])
        
        new_keywords = []
        for item in keywords:
            kid = f"kw_{item[1]}_{hashlib.md5(item[0].encode()).hexdigest()[:16]}"
            if kid not in existing_ids:
                new_keywords.append(item)
        
        skipped = len(keywords) - len(new_keywords)
        if skipped > 0:
            print(f"   ⏭️ 跳过 {skipped} 个已存在的关键词")
        
        keywords = new_keywords
        total = len(keywords)
        success = 0
        
        for i in range(0, total, batch_size):
            batch = keywords[i:i + batch_size]
            texts = [item[0] for item in batch]
            categories = [item[1] for item in batch]
            
            for retry in range(3):
                try:
                    vectors = []
                    for t in texts:
                        vectors.append(self.embedder.embed_text(t))
                        time.sleep(0.6)
                    
                    ids = [f"kw_{categories[j]}_{hashlib.md5(texts[j].encode()).hexdigest()[:16]}" for j in range(len(batch))]
                    metadatas = [{
                        "type": categories[j],
                        "category": categories[j],
                        "content_preview": texts[j][:100],
                        "source": "keyword_import"
                    } for j in range(len(batch))]
                    
                    self.collection.upsert(
                        embeddings=vectors,
                        documents=texts,
                        metadatas=metadatas,
                        ids=ids
                    )
                    
                    success += len(batch)
                    print(f"   📥 已导入 {success}/{total} 个关键词...")
                    break
                    
                except Exception as e:
                    if retry < 2:
                        wait = 3 * (retry + 1)
                        print(f"   🔄 重试第{retry+1}次 (等待{wait}秒)...")
                        time.sleep(wait)
                    else:
                        print(f"   ⚠️ 导入失败{i}-{i+len(batch)}): {str(e)[:80]}")
            
            time.sleep(1)
        
        return success
    def search_similar(self, query_vector: List[float], n_results: int = 5, 
                       where: Dict = None) -> List[Dict]:
        results = self.collection.query(
            query_embeddings=[query_vector],
            n_results=n_results,
            where=where,
            include=["documents", "metadatas", "distances"]
        )
        
        similar_cases = []
        if results and results["ids"] and results["ids"][0]:
            for i in range(len(results["ids"][0])):
                similar_cases.append({
                    "id": results["ids"][0][i],
                    "content": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i],
                    "similarity": 1 - results["distances"][0][i]
                })
        
        return similar_cases
    
    def check_text_risk(self, text: str, threshold: float = 0.85) -> Dict:
        try:
            query_vector = self.embedder.embed_text(text)
            similar_cases = self.search_similar(query_vector, n_results=3)
            
            max_similarity = 0.0
            matched_cases = []
            
            for case in similar_cases:
                sim = case["similarity"]
                if sim > max_similarity:
                    max_similarity = sim
                if sim >= threshold:
                    matched_cases.append(case)
            
            risk_score = min(max_similarity * 1.2, 1.0)
            
            return {
                "is_safe": max_similarity < threshold,
                "risk_score": round(risk_score, 4),
                "max_similarity": round(max_similarity, 4),
                "matched_count": len(matched_cases),
                "similar_cases": matched_cases[:3]
            }
        except Exception as e:
            print(f"检查文本风险时出错: {e}")
            return {"is_safe": True, "risk_score": 0.0, "error": str(e)}
    
    def check_image_risk(self, image_path: str, threshold: float = 0.80) -> Dict:
        try:
            query_vector = self.embedder.embed_image(image_path)
            similar_cases = self.search_similar(query_vector, n_results=5, where={"type": "image"})
            
            max_similarity = 0.0
            matched_cases = []
            
            for case in similar_cases:
                sim = case["similarity"]
                if sim > max_similarity:
                    max_similarity = sim
                if sim >= threshold:
                    matched_cases.append(case)
            
            risk_score = min(max_similarity * 1.25, 1.0)
            
            return {
                "is_safe": max_similarity < threshold,
                "risk_score": round(risk_score, 4),
                "max_similarity": round(max_similarity, 4),
                "matched_count": len(matched_cases),
                "similar_cases": matched_cases[:3]
            }
        except Exception as e:
            print(f"检查图片风险时出错: {e}")
            return {"is_safe": True, "risk_score": 0.0, "error": str(e)}
    
    def get_stats(self) -> Dict:
        count = self.collection.count()
        return {
            "total_cases": count,
            "collection_name": self.collection.name
        }
    
    def initialize_default_cases(self):
        default_cases = [
            ("text", "色情内容描述", {"category": "porn"}),
            ("text", "暴力血腥描述", {"category": "violence"}),
            ("text", "政治敏感言论", {"category": "political"}),
            ("text", "赌博诈骗信息", {"category": "gambling"}),
            ("text", "侮辱谩骂言论", {"category": "abuse"}),
            ("text", "毒品相关内容", {"category": "drug"}),
            ("text", "恐怖主义宣传", {"category": "terrorism"}),
        ]
        
        for case_type, content, meta in default_cases:
            self.add_sensitive_case(content, case_type, meta)
        
        print(f"\n📚 已初始化 {len(default_cases)} 个默认敏感案例")

def create_vector_store():
    return VectorStore()
