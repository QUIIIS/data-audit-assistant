#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import os
import json
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.integrated_engine import IntegratedAuditEngine

def print_banner():
    banner = """
╔══════════════════════════════════════════════╗
║      智能数据审核助手 v3.2                    ║
║                                              ║
║  文本: 向量库 -> LLM -> 人工兜底              ║
║  图片: 纯LLM审核                              ║
╚══════════════════════════════════════════════╝
    """
    print(banner)

def is_image_path(text: str) -> bool:
    """判断输入是否为图片路径"""
    image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']
    
    clean = text.strip().strip('"').strip("'")
    clean_lower = clean.lower()
    
    if any(clean_lower.endswith(ext) for ext in image_extensions):
        if os.path.exists(clean):
            return True
    
    return False

def save_audit_log(content, result):
    """保存审核日志（用于统计仪表盘）"""
    os.makedirs("logs", exist_ok=True)
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "content": content[:100],
        "final_action": result.get("final_action"),
        "risk_score": result.get("risk_score", 0),
        "confidence": result.get("confidence", 0),
        "processing_time": result.get("processing_time", 0)
    }
    log_file = f"logs/audit_{datetime.now().strftime('%Y%m%d')}.json"
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

def show_dashboard():
    """展示统计仪表盘"""
    log_file = f"logs/audit_{datetime.now().strftime('%Y%m%d')}.json"
    if not os.path.exists(log_file):
        print("\n📊 今日暂无审核记录")
        return
    
    logs = []
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    logs.append(json.loads(line))
                except:
                    pass
    
    if not logs:
        print("\n📊 今日暂无审核记录")
        return
    
    total = len(logs)
    blocked = sum(1 for l in logs if l.get("final_action") == "block")
    passed = sum(1 for l in logs if l.get("final_action") == "pass")
    reviewed = sum(1 for l in logs if l.get("final_action") == "review")
    avg_risk = sum(l.get("risk_score", 0) for l in logs) / total
    avg_conf = sum(l.get("confidence", 0) for l in logs) / total
    avg_time = sum(l.get("processing_time", 0) for l in logs) / total
    auto_rate = (passed + blocked) / total * 100 if total > 0 else 0
    
    print(f"""
╔══════════════════════════════════╗
║       审核效能仪表盘              ║
╠══════════════════════════════════╣
║  今日审核:   {total:>6} 条            ║
║  ├ 🔴 违规:  {blocked:>6} ({blocked/total*100:>5.1f}%)     ║
║  ├ ✅ 安全:  {passed:>6} ({passed/total*100:>5.1f}%)     ║
║  └ 🟡 复核:  {reviewed:>6} ({reviewed/total*100:>5.1f}%)     ║
╠══════════════════════════════════╣
║  平均风险:   {avg_risk:>6.2f}              ║
║  平均置信:   {avg_conf:>6.2f}              ║
║  平均耗时:   {avg_time:>6.1f}s             ║
║  自动化率:   {auto_rate:>6.1f}%             ║
╚══════════════════════════════════╝
""")

def show_logs():
    """查看今日审核日志详情"""
    log_file = f"logs/audit_{datetime.now().strftime('%Y%m%d')}.json"
    if not os.path.exists(log_file):
        print("\n📭 今日暂无审核记录")
        return
    
    logs = []
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    logs.append(json.loads(line))
                except:
                    pass
    
    if not logs:
        print("\n📭 今日暂无审核记录")
        return
    
    while True:
        print(f"""
╔══════════════════════════════════╗
║  审核日志 ({len(logs)}条)                 ║
╠══════════════════════════════════╣
║  [1] 全部                       ║
║  [2] 🔴 违规                    ║
║  [3] ✅ 安全                    ║
║  [4] 🟡 复核                    ║
║  [q] 返回                      ║
╚══════════════════════════════════╝
""")
        choice = input("请选择: ").strip().lower()
        
        if choice == 'q':
            break
        
        filtered = logs
        if choice == '2':
            filtered = [l for l in logs if l.get("final_action") == "block"]
        elif choice == '3':
            filtered = [l for l in logs if l.get("final_action") == "pass"]
        elif choice == '4':
            filtered = [l for l in logs if l.get("final_action") == "review"]
        
        if not filtered:
            print("\n   无匹配记录")
            continue
        
        action_map = {"block": "🔴", "pass": "✅", "review": "🟡"}
        
        print(f"\n{'─' * 60}")
        for i, l in enumerate(filtered, 1):
            icon = action_map.get(l.get("final_action"), "❓")
            print(f"  {i}. {icon} [{l.get('risk_score', 0):.2f}] {l.get('content', '')[:60]}")
            print(f"     置信度: {l.get('confidence', 0):.2f} | 耗时: {l.get('processing_time', 0):.2f}秒")
            print(f"     时间: {l.get('timestamp', '')[:19]}")
        print(f"{'─' * 60}")
        
        input("\n按回车返回...")

def batch_audit(filepath, engine):
    """批量审核文本文件"""
    if not os.path.exists(filepath):
        print(f"❌ 文件不存在: {filepath}")
        return
    
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = [line.strip() for line in f if line.strip()]
    
    if not lines:
        print("❌ 文件为空")
        return
    
    print(f"\n📦 批量审核开始，共 {len(lines)} 条内容\n")
    
    results = []
    for i, text in enumerate(lines, 1):
        result = engine.audit(text)
        save_audit_log(text, result)
        results.append({
            "content": text,
            "action": result.get("final_action"),
            "risk_score": result.get("risk_score", 0),
            "confidence": result.get("confidence", 0),
            "time": result.get("processing_time", 0)
        })
        action = result.get("final_action", "?")
        if action == "block":
            tag = "🔴 违规"
        elif action == "pass":
            tag = "✅ 安全"
        else:
            tag = "🟡 复核"
        print(f"  [{i}/{len(lines)}] {tag} | {text[:40]}{'...' if len(text) > 40 else ''}")
    
    total = len(results)
    blocked = sum(1 for r in results if r["action"] == "block")
    passed = sum(1 for r in results if r["action"] == "pass")
    reviewed = sum(1 for r in results if r["action"] == "review")
    total_time = sum(r["time"] for r in results)
    
    print(f"\n{'─' * 50}")
    print(f"批量审核完成: {total}条 | 🔴{blocked} ✅{passed} 🟡{reviewed}")
    print(f"耗时: {total_time:.1f}s | 平均: {total_time/total:.1f}s/条")
    print(f"{'─' * 50}")
    
    if blocked:
        print(f"\n🔴 违规拦截 ({blocked}条):")
        for r in results:
            if r["action"] == "block":
                print(f"   [{r['risk_score']:.2f}] {r['content'][:50]}")
    
    if passed:
        print(f"\n✅ 安全放行 ({passed}条):")
        for r in results:
            if r["action"] == "pass":
                print(f"   [{r['risk_score']:.2f}] {r['content'][:50]}")
    
    if reviewed:
        print(f"\n🟡 人工复核 ({reviewed}条):")
        for r in results:
            if r["action"] == "review":
                print(f"   [{r['risk_score']:.2f}] {r['content'][:50]}")
    
    os.makedirs("results", exist_ok=True)
    out_file = f"results/batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n📄 结果已导出: {out_file}")

def main():
    print_banner()
    print("\n⏳ 正在初始化 AI 审核系统...")
    try:
        engine = IntegratedAuditEngine()
        print("\n✅ 系统就绪！\n")
        print("💡 提示:")
        print("   - 直接输入文字 -> 文本审核")
        print("   - 输入图片路径 -> 图片审核")
        print("   - 输入 q -> 退出程序")
        print("   - 输入 import -> 导入敏感词库到向量数据库")
        print("   - 输入 stats -> 查看审核统计仪表盘")
        print("   - 输入 logs -> 查看审核日志详情")
        print("   - 输入 batch 文件路径 -> 批量审核\n")
    except Exception as e:
        print(f"\n❌ 初始化失败: {e}")
        return

    while True:
        print("\n" + "=" * 70)
        user_input = input("请输入要审核的内容 (输入 q 退出): ").strip()

        if user_input.lower() == 'q':
            print("\n👋 再见！")
            break

        if user_input.lower() == 'import': 
            engine.import_keywords_to_vectordb(max_per_category=500)
            continue

        if user_input.lower() == 'stats':
            show_dashboard()
            continue

        if user_input.lower() == 'logs':
            show_logs()
            continue

        if user_input.lower().startswith('batch '):
            filepath = user_input[6:].strip()
            batch_audit(filepath, engine)
            continue

        if not user_input.strip():
            print("❌ 输入不能为空")
            continue

        if is_image_path(user_input):
            print(f"\n检测到图片路径，启动图片审核...")
            result = engine.audit_image(user_input)
        else:
            print(f"\n检测到文本内容，启动文本审核...")
            result = engine.audit(user_input)

        print(engine.format_report(result))
        save_audit_log(user_input, result)

if __name__ == "__main__":
    main()