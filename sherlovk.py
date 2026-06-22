#!/usr/bin/env python3
import sys
import argparse
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.align import Align
from rich.text import Text
from rich import box

import scrapers
import analyzer

console = Console()

BANNER = """
[bold cyan] ██████╗██╗  ██╗███████╗██████╗ ██╗      ██████╗ ██╗   ██╗██╗  ██╗[/bold cyan]
[bold cyan]██╔════╝██║  ██║██╔════╝██╔══██╗██║     ██╔═══██╗██║   ██║██║ ██╔╝[/bold cyan]
[bold blue]███████╗███████║█████╗  ██████╔╝██║     ██║   ██║██║   ██║█████╔╝ [/bold blue]
[bold blue]╚════██║██╔══██║██╔══╝  ██╔══██╗██║     ██║   ██║╚██╗ ██╔╝██╔═██╗ [/bold blue]
[bold magenta]███████║██║  ██║███████╗██║  ██║███████╗╚██████╔╝ ╚████╔╝ ██║  ██╗[/bold magenta]
[bold magenta]╚══════╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═╝╚══════╝ ╚═════╝   ╚═══╝  ╚═╝  ╚═╝[/bold magenta]
             [bold yellow]Investigador de Codinomes, Identidades e Rastro Digital[/bold yellow]
"""

def print_banner():
    console.print(Align.center(BANNER))
    console.print(Align.center("[bold white]Investigue avatar, estilometria de biografia e trackers correlacionados.[/bold white]"))
    console.print(Align.center("[dim]Desenvolvido para análise de inteligência de fontes abertas (OSINT)[/dim]\n"))

def format_links(links):
    if not links:
        return "[dim]Nenhum link encontrado[/dim]"
    return "\n".join([f"[link={l}]{l}[/link]" for l in links])

def display_profiles_table(profiles):
    table = Table(title="[bold green]Perfis Identificados[/bold green]", box=box.ROUNDED, expand=True)
    table.add_column("Plataforma", style="cyan", width=15)
    table.add_column("Username", style="yellow", width=15)
    table.add_column("URL do Perfil", style="magenta")
    table.add_column("Avatar (URL)", style="blue", max_width=40, overflow="ellipsis")
    table.add_column("Links Detectados", style="green", max_width=30, overflow="ellipsis")

    for plat, p in profiles.items():
        links_str = f"{len(p['links'])} links" if p["links"] else "0"
        avatar_display = p["avatar_url"] if p["avatar_url"] else "Não encontrado"
        table.add_row(
            p["platform"],
            p["username"],
            p["profile_url"],
            avatar_display,
            links_str
        )

    console.print(table)

def run_cross_comparison(profiles):
    """Compare all found profiles pairwise."""
    p_names = list(profiles.keys())
    if len(p_names) < 2:
        console.print("\n[yellow]⚠️  Poucos perfis encontrados para comparação automática (mínimo: 2).[/yellow]")
        return

    console.print(Panel("[bold green]🔍 Iniciando Análise Cruzada de Identidades...[/bold green]", expand=False))
    
    # We will scan and crawl all links in advance to speed up comparisons
    crawled_cache = {}
    
    # Run comparison pairwise
    for i in range(len(p_names)):
        for j in range(i + 1, len(p_names)):
            p1 = profiles[p_names[i]]
            p2 = profiles[p_names[j]]
            
            compare_pair(p1, p2, crawled_cache)

def compare_pair(p1, p2, crawled_cache):
    console.print(Panel(
        f"[bold white]Comparação: [cyan]{p1['platform']} ({p1['username']})[/cyan]  ⇄  [cyan]{p2['platform']} ({p2['username']})[/cyan][/bold white]",
        box=box.DOUBLE,
        border_style="magenta"
    ))

    # 1. Image Hash Analysis
    avatar_similarity = 0.0
    hash1, hash2 = None, None
    
    if p1["avatar_url"] and p2["avatar_url"]:
        with console.status("[bold blue]Comparando imagens de avatar (Perceptual Hashing)...[/bold blue]"):
            avatar_similarity, hash1, hash2 = analyzer.compute_image_similarity(p1["avatar_url"], p2["avatar_url"])

    # 2. Stylometry
    with console.status("[bold blue]Analisando estilometria de biografias...[/bold blue]"):
        bio_results = analyzer.compare_bios(p1["bio"], p2["bio"])
    
    # 3. Crawler & Trackers
    trackers1 = {}
    trackers2 = {}
    
    # Inspect links for p1
    with console.status(f"[bold blue]Rastreando links de {p1['platform']}...[/bold blue]"):
        for l in p1["links"]:
            if l not in crawled_cache:
                crawled_cache[l] = analyzer.inspect_url(l)
            # Combine trackers
            for k, v in crawled_cache[l]["trackers"].items():
                trackers1.setdefault(k, []).extend(v)
                
    # Inspect links for p2
    with console.status(f"[bold blue]Rastreando links de {p2['platform']}...[/bold blue]"):
        for l in p2["links"]:
            if l not in crawled_cache:
                crawled_cache[l] = analyzer.inspect_url(l)
            # Combine trackers
            for k, v in crawled_cache[l]["trackers"].items():
                trackers2.setdefault(k, []).extend(v)

    # Deduplicate list values in trackers
    trackers1 = {k: list(set(v)) for k, v in trackers1.items()}
    trackers2 = {k: list(set(v)) for k, v in trackers2.items()}
    
    shared_trackers = analyzer.cross_reference_trackers(trackers1, trackers2)

    # Calculate Verdict
    # Scoring:
    # - Shared tracker matching = instant 95%+
    # - Avatar match >= 90% = +45%
    # - Bio similarity (overall_similarity) = contributes up to 45%
    score = 0.0
    reasons = []
    
    if shared_trackers:
        score = 98.0
        reasons.append("Trackers de marketing/analytics idênticos encontrados nos websites vinculados")
    else:
        if avatar_similarity >= 90.0:
            score += 45.0
            reasons.append(f"Avatares idênticos ou extremamente similares ({avatar_similarity:.1f}% de similaridade visual)")
        elif avatar_similarity >= 70.0:
            score += 25.0
            reasons.append(f"Avatares visualmente similares ({avatar_similarity:.1f}% de similaridade visual)")
        elif avatar_similarity > 0:
            reasons.append(f"Diferença visual acentuada nos avatares ({avatar_similarity:.1f}% de similaridade visual)")
            
        bio_sim = bio_results["overall_similarity"]
        if bio_sim >= 85.0:
            score += 45.0
            reasons.append(f"Biografias quase idênticas ({bio_sim:.1f}% similaridade estilométrica)")
        elif bio_sim >= 60.0:
            score += 30.0
            reasons.append(f"Padrões de escrita/biografias muito próximos ({bio_sim:.1f}% similaridade estilométrica)")
        elif bio_sim >= 35.0:
            score += 15.0
            reasons.append(f"Leve correlação de escrita ({bio_sim:.1f}% similaridade estilométrica)")
        else:
            reasons.append(f"Padrão de biografia inconsistente ou ausente ({bio_sim:.1f}% de similaridade)")

    # Normalize score
    score = min(score, 100.0)
    
    # Verdict color & label
    if score >= 90.0:
        verdict = "[bold green]CONFIRMADO / ALTA CONFIANÇA[/bold green]"
        verdict_panel_style = "green"
    elif score >= 60.0:
        verdict = "[bold yellow]PROVÁVEL / MÉDIA CONFIANÇA[/bold yellow]"
        verdict_panel_style = "yellow"
    elif score >= 30.0:
        verdict = "[bold orange3]BAIXA CORRELAÇÃO / POSSÍVEL IMPOSTOR[/bold orange3]"
        verdict_panel_style = "orange3"
    else:
        verdict = "[bold red]SEM CORRELAÇÃO / DIFERENTES[/bold red]"
        verdict_panel_style = "red"

    # Display results
    # 1. Avatar Sub-Panel
    avatar_table = Table(box=box.SIMPLE, show_header=False)
    avatar_table.add_row("[bold]Avatar 1:[/bold]", p1["avatar_url"] or "[dim]Não informado[/dim]")
    avatar_table.add_row("[bold]Avatar 2:[/bold]", p2["avatar_url"] or "[dim]Não informado[/dim]")
    if hash1:
        avatar_table.add_row("[bold]Perceptual Hash 1:[/bold]", f"[cyan]{hash1}[/cyan]")
        avatar_table.add_row("[bold]Perceptual Hash 2:[/bold]", f"[cyan]{hash2}[/cyan]")
        avatar_table.add_row("[bold]Similaridade Visual:[/bold]", f"[bold green]{avatar_similarity:.2f}%[/bold green]")
        
        # Reverse image links for both
        links_p1 = analyzer.generate_reverse_image_search_links(p1["avatar_url"])
        links_p2 = analyzer.generate_reverse_image_search_links(p2["avatar_url"])
        
        links_str = "[bold]Busca Reversa (Avatar 1):[/bold]\n" + "\n".join([f"  - {k}: {v}" for k, v in links_p1.items()])
        links_str += "\n\n[bold]Busca Reversa (Avatar 2):[/bold]\n" + "\n".join([f"  - {k}: {v}" for k, v in links_p2.items()])
        avatar_table.add_row("[bold]Links de Busca Reversa:[/bold]", links_str)
    else:
        avatar_table.add_row("[bold]Similaridade Visual:[/bold]", "[dim]N/A (Imagens ausentes)[/dim]")

    console.print(Panel(avatar_table, title="🖼️  Identidade Visual (Comparação de Imagens)", border_style="blue"))

    # 2. Stylometry Sub-Panel
    stylometry_table = Table(box=box.SIMPLE, show_header=False)
    stylometry_table.add_row("[bold]Bio 1:[/bold]", f'"{p1["bio"]}"' if p1["bio"] else "[dim]Sem Biografia[/dim]")
    stylometry_table.add_row("[bold]Bio 2:[/bold]", f'"{p2["bio"]}"' if p2["bio"] else "[dim]Sem Biografia[/dim]")
    
    if p1["bio"] and p2["bio"]:
        stylometry_table.add_row("[bold]Jaccard (Palavras):[/bold]", f"{bio_results['jaccard_word_similarity']:.1f}%")
        stylometry_table.add_row("[bold]3-Grams (Substrings):[/bold]", f"{bio_results['ngram_similarity']:.1f}%")
        stylometry_table.add_row("[bold]Padrão de Pontuação:[/bold]", f"{bio_results['punctuation_similarity']:.1f}%")
        
        emoji_desc = "Sim" if bio_results["emoji_match"] else "Não"
        if "emojis_profile1" in bio_results and (bio_results["emojis_profile1"] or bio_results["emojis_profile2"]):
            e1 = "".join(bio_results["emojis_profile1"]) or "[dim]Nenhum[/dim]"
            e2 = "".join(bio_results["emojis_profile2"]) or "[dim]Nenhum[/dim]"
            emoji_desc += f" (P1: {e1} | P2: {e2})"
        stylometry_table.add_row("[bold]Uso de Emojis:[/bold]", emoji_desc)
        stylometry_table.add_row("[bold]Similaridade Estilométrica Geral:[/bold]", f"[bold green]{bio_results['overall_similarity']:.1f}%[/bold green]")
    else:
        stylometry_table.add_row("[bold]Similaridade Estilométrica Geral:[/bold]", "[dim]N/A (Falta de biografia para um ou ambos os perfis)[/dim]")

    console.print(Panel(stylometry_table, title="✍️  Análise Estilométrica (Padrões de Escrita)", border_style="magenta"))

    # 3. Trackers & Footprint Sub-Panel
    tracker_table = Table(box=box.SIMPLE, show_header=False)
    
    links_p1_str = ", ".join(p1["links"]) if p1["links"] else "Nenhum"
    links_p2_str = ", ".join(p2["links"]) if p2["links"] else "Nenhum"
    tracker_table.add_row("[bold]Links no Perfil 1:[/bold]", links_p1_str)
    tracker_table.add_row("[bold]Links no Perfil 2:[/bold]", links_p2_str)
    
    # Combined trackers display
    def format_trackers(trackers):
        if not trackers:
            return "[dim]Nenhum ID detectado[/dim]"
        return "\n".join([f"  • [yellow]{k}[/yellow]: {', '.join(v)}" for k, v in trackers.items()])
        
    tracker_table.add_row("[bold]Trackers Perfil 1:[/bold]", format_trackers(trackers1))
    tracker_table.add_row("[bold]Trackers Perfil 2:[/bold]", format_trackers(trackers2))
    
    if shared_trackers:
        shared_str = "\n".join([f"  🔥 [bold red]{k}[/bold red]: {', '.join(v)}" for k, v in shared_trackers.items()])
        tracker_table.add_row("[bold]Rastreadores Compartilhados:[/bold]", shared_str)
    else:
        tracker_table.add_row("[bold]Rastreadores Compartilhados:[/bold]", "[green]Nenhum tracker compartilhado encontrado[/green]")

    console.print(Panel(tracker_table, title="🌐  Pegada Digital (Links & IDs de Rastreamento)", border_style="green"))

    # 4. Verdict Panel
    verdict_text = Text()
    verdict_text.append(f"Veredito: ", style="bold white")
    verdict_text.append(f"{verdict}\n", style="bold")
    verdict_text.append(f"Score de Correlação: {score:.1f}%\n\n", style="bold cyan")
    verdict_text.append("Evidências e Fatores:\n", style="bold underline")
    for r in reasons:
        verdict_text.append(f" • {r}\n", style="white")
        
    console.print(Panel(verdict_text, title="⚖️  Análise Final & Conclusão", border_style=verdict_panel_style))

def interactive_menu():
    while True:
        console.clear()
        print_banner()
        console.print("[bold]Menu Principal:[/bold]")
        console.print("1. Buscar Codinome/Username em redes sociais")
        console.print("2. Comparar URLs de perfis específicas")
        console.print("3. Sair")
        
        choice = console.input("\n[bold green]Escolha uma opção (1-3):[/bold green] ").strip()
        
        if choice == "1":
            username = console.input("[bold cyan]Digite o username/codinome para investigar:[/bold cyan] ").strip()
            if username:
                run_username_scan(username)
                console.input("\nPressione Enter para voltar ao menu principal...")
        elif choice == "2":
            console.print("\n[bold cyan]Digite as URLs de perfis que deseja comparar (separe com espaços ou vírgulas):[/bold cyan]")
            urls_input = console.input("URLs: ").strip()
            if urls_input:
                # split by space or comma
                urls = [u.strip() for u in re.split(r"[\s,]+", urls_input) if u.strip()]
                if len(urls) >= 2:
                    run_compare_urls(urls)
                else:
                    console.print("[red]Erro: Você precisa digitar pelo menos 2 URLs para comparação.[/red]")
                console.input("\nPressione Enter para voltar ao menu principal...")
        elif choice == "3":
            console.print("[bold green]Obrigado por usar o Sherlovk. Até a próxima investigação!🕵️[/bold green]")
            sys.exit(0)

def run_username_scan(username):
    console.print(f"\n[bold green]🔍 Iniciando investigação para o codinome:[/bold green] [bold yellow]@{username}[/bold yellow]\n")
    
    profiles = {}
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        # GitHub
        t_gh = progress.add_task("[cyan]Investigando GitHub...", total=None)
        gh = scrapers.fetch_github(username)
        if gh:
            profiles["GitHub"] = gh
        progress.remove_task(t_gh)
        
        # GitLab
        t_gl = progress.add_task("[cyan]Investigando GitLab...", total=None)
        gl = scrapers.fetch_gitlab(username)
        if gl:
            profiles["GitLab"] = gl
        progress.remove_task(t_gl)
        
        # Dev.to
        t_dev = progress.add_task("[cyan]Investigando Dev.to...", total=None)
        dev = scrapers.fetch_devto(username)
        if dev:
            profiles["Dev.to"] = dev
        progress.remove_task(t_dev)
        
        # Medium
        t_med = progress.add_task("[cyan]Investigando Medium...", total=None)
        med = scrapers.fetch_medium(username)
        if med:
            profiles["Medium"] = med
        progress.remove_task(t_med)
        
        # Twitter
        t_tw = progress.add_task("[cyan]Investigando Twitter (via Nitter)...", total=None)
        tw = scrapers.fetch_nitter(username)
        if tw:
            profiles["Twitter"] = tw
        progress.remove_task(t_tw)

    if not profiles:
        console.print(f"[bold red]❌ Nenhum perfil público encontrado para o codinome @{username}.[/bold red]")
        return
        
    display_profiles_table(profiles)
    run_cross_comparison(profiles)

def run_compare_urls(urls):
    console.print(f"\n[bold green]🔍 Carregando e analisando URLs fornecidas...[/bold green]\n")
    
    profiles = {}
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        for idx, url in enumerate(urls):
            t_url = progress.add_task(f"[cyan]Analisando URL #{idx+1}: {url[:40]}...[/cyan]", total=None)
            p = scrapers.fetch_generic_url(url)
            if p:
                key = p["platform"]
                # make key unique if duplicates
                if key in profiles:
                    key = f"{key}_{idx}"
                profiles[key] = p
            progress.remove_task(t_url)
            
    if len(profiles) < 2:
        console.print("[bold red]❌ Falha ao carregar perfis válidos suficientes das URLs fornecidas.[/bold red]")
        return
        
    display_profiles_table(profiles)
    run_cross_comparison(profiles)

def main():
    parser = argparse.ArgumentParser(description="Sherlovk - Investigador de Identidades e Codinomes Digital (OSINT)")
    parser.add_argument("-u", "--username", help="Codinome/username para buscar e comparar automaticamente nas redes sociais.")
    parser.add_argument("-c", "--compare", nargs="+", help="Comparar diretamente duas ou mais URLs de perfis específicas.")
    
    args = parser.parse_code = parser.parse_args()
    
    if args.username:
        print_banner()
        run_username_scan(args.username)
    elif args.compare:
        print_banner()
        if len(args.compare) >= 2:
            run_compare_urls(args.compare)
        else:
            console.print("[bold red]Erro: --compare exige pelo menos 2 URLs.[/bold red]")
    else:
        # Default to interactive menu
        interactive_menu()

if __name__ == "__main__":
    main()
