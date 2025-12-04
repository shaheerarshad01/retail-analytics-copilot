"""
DSPy optimization script for RouterModule
Uses BootstrapFewShot with handcrafted training examples
"""
import dspy
from agent.dspy_signatures import RouterModule, configure_dspy_lm


# ===== Training Examples =====

TRAINING_EXAMPLES = [
    # RAG-only questions (policy lookups, definitions)
    dspy.Example(
        question="According to the product policy, what is the return window for unopened Beverages?",
        route="rag"
    ).with_inputs("question"),
    
    dspy.Example(
        question="What dates are included in the Summer Beverages 1997 campaign?",
        route="rag"
    ).with_inputs("question"),
    
    dspy.Example(
        question="How is Average Order Value (AOV) defined in the KPI documentation?",
        route="rag"
    ).with_inputs("question"),
    
    dspy.Example(
        question="What is the return policy for perishable items?",
        route="rag"
    ).with_inputs("question"),
    
    # SQL-only questions (pure data aggregation)
    dspy.Example(
        question="What is the total revenue for all orders in the database?",
        route="sql"
    ).with_inputs("question"),
    
    dspy.Example(
        question="How many products are in the database?",
        route="sql"
    ).with_inputs("question"),
    
    dspy.Example(
        question="List the top 5 customers by order count.",
        route="sql"
    ).with_inputs("question"),
    
    dspy.Example(
        question="What is the average unit price across all products?",
        route="sql"
    ).with_inputs("question"),
    
    # Hybrid questions (requiring both doc context and database queries)
    dspy.Example(
        question="During Summer Beverages 1997, which product category had the highest total quantity sold?",
        route="hybrid"
    ).with_inputs("question"),
    
    dspy.Example(
        question="What was the Average Order Value during Winter Classics 1997?",
        route="hybrid"
    ).with_inputs("question"),
    
    dspy.Example(
        question="Total revenue from Beverages category during Summer Beverages 1997 dates.",
        route="hybrid"
    ).with_inputs("question"),
    
    dspy.Example(
        question="Who was the top customer by gross margin in 1997 using the KPI definition?",
        route="hybrid"
    ).with_inputs("question"),
]


# ===== Metric =====

def classification_accuracy(example, prediction, trace=None) -> float:
    """Check if predicted route matches expected route"""
    return float(example.route.lower() == prediction.lower())


# ===== Main Optimization =====

def optimize_router():
    """Run BootstrapFewShot optimization on RouterModule"""
    print("=" * 60)
    print("DSPy Router Optimization")
    print("=" * 60)
    
    # Configure DSPy
    configure_dspy_lm()
    
    # Create router
    router = RouterModule()
    
    # Evaluate before optimization
    print("\n📊 Evaluating BEFORE optimization...")
    correct_before = 0
    for example in TRAINING_EXAMPLES:
        prediction = router.forward(question=example.question)
        is_correct = classification_accuracy(example, prediction)
        correct_before += is_correct
        status = "✅" if is_correct else "❌"
        print(f"  {status} Q: {example.question[:60]}... → {prediction} (expected: {example.route})")
    
    accuracy_before = correct_before / len(TRAINING_EXAMPLES)
    print(f"\n📈 Accuracy BEFORE: {accuracy_before:.2%} ({int(correct_before)}/{len(TRAINING_EXAMPLES)} correct)")
    
    # Optimize with BootstrapFewShot
    print("\n🔧 Running BootstrapFewShot optimization...")
    optimizer = dspy.BootstrapFewShot(
        metric=classification_accuracy,
        max_bootstrapped_demos=4,
        max_labeled_demos=4
    )
    
    optimized_router = optimizer.compile(
        student=router,
        trainset=TRAINING_EXAMPLES
    )
    
    # Evaluate after optimization
    print("\n📊 Evaluating AFTER optimization...")
    correct_after = 0
    for example in TRAINING_EXAMPLES:
        prediction = optimized_router.forward(question=example.question)
        is_correct = classification_accuracy(example, prediction)
        correct_after += is_correct
        status = "✅" if is_correct else "❌"
        print(f"  {status} Q: {example.question[:60]}... → {prediction} (expected: {example.route})")
    
    accuracy_after = correct_after / len(TRAINING_EXAMPLES)
    print(f"\n📈 Accuracy AFTER: {accuracy_after:.2%} ({int(correct_after)}/{len(TRAINING_EXAMPLES)} correct)")
    
    # Summary
    delta = accuracy_after - accuracy_before
    print("\n" + "=" * 60)
    print(f"✨ Optimization Complete!")
    print(f"   Before: {accuracy_before:.2%}")
    print(f"   After:  {accuracy_after:.2%}")
    print(f"   Delta:  {delta:+.1%} percentage points")
    print("=" * 60)
    
    # Save optimized router
    print("\n💾 Saving optimized router...")
    optimized_router.save("models/optimized_router.json")
    print("   Saved to: models/optimized_router.json")
    
    return optimized_router


if __name__ == "__main__":
    import os
    os.makedirs("models", exist_ok=True)
    optimize_router()
