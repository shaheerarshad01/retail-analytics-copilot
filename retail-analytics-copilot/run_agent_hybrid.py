"""
Main entry point for the hybrid agent
"""
import json
import click
from pathlib import Path
from rich.console import Console
from rich.progress import track
from agent.graph_hybrid import HybridAgent

console = Console()


@click.command()
@click.option('--batch', required=True, help='Path to JSONL file with questions')
@click.option('--out', required=True, help='Output JSONL file path')
@click.option('--db', default='data/northwind.sqlite', help='Database path')
@click.option('--docs', default='docs', help='Documents directory')
def main(batch: str, out: str, db: str, docs: str):
    """
    Run the hybrid agent on a batch of questions
    """
    console.print("[bold blue]Retail Analytics Copilot[/bold blue]")
    console.print(f"Loading questions from: {batch}")
    
    # Load questions
    questions = []
    with open(batch, 'r') as f:
        for line in f:
            questions.append(json.loads(line))
    
    console.print(f"Loaded {len(questions)} questions")
    
    # Initialize agent
    console.print("[yellow]Initializing agent...[/yellow]")
    agent = HybridAgent(db_path=db, docs_dir=docs)
    console.print("[green]Agent ready![/green]\n")
    
    # Process questions
    results = []
    for q in track(questions, description="Processing questions..."):
        console.print(f"\n[cyan]Question ID:[/cyan] {q['id']}")
        console.print(f"[cyan]Question:[/cyan] {q['question']}")
        
        try:
            result = agent.run(
                question=q['question'],
                format_hint=q['format_hint']
            )
            
            output = {
                "id": q["id"],
                "final_answer": result["final_answer"],
                "sql": result["sql"],
                "confidence": round(result["confidence"], 2),
                "explanation": result["explanation"],
                "citations": result["citations"]
            }
            
            console.print(f"[green]Answer:[/green] {result['final_answer']}")
            console.print(f"[green]Confidence:[/green] {result['confidence']:.2f}")
            console.print(f"[green]Citations:[/green] {', '.join(result['citations'][:5])}")
            
            # Print trace
            console.print("[dim]Trace:[/dim]")
            for trace_item in result.get("trace", [])[:5]:
                console.print(f"  [dim]- {trace_item}[/dim]")
            
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            output = {
                "id": q["id"],
                "final_answer": None,
                "sql": "",
                "confidence": 0.0,
                "explanation": f"Error: {str(e)}",
                "citations": []
            }
        
        results.append(output)
    
    # Write results
    console.print(f"\n[yellow]Writing results to: {out}[/yellow]")
    with open(out, 'w') as f:
        for result in results:
            f.write(json.dumps(result) + '\n')
    
    console.print(f"[bold green]Done! Processed {len(results)} questions[/bold green]")


if __name__ == "__main__":
    main()