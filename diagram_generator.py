#!/usr/bin/env python3
"""
Generatore di diagrammi a blocchi da definizioni testuali.

Questo script legge un file di testo che descrive le relazioni tra nodi con la sintassi
"A --> B" e produce un diagramma utilizzando Graphviz. È possibile personalizzare
orientamento, formato di output, forma predefinita dei nodi, colore di sfondo e tema.

Esempio di file di input (diagram.txt):

    # Diagramma di esempio
    Inizio [shape=ellipse]
    Inizio --> Decisione [label=Inizio]
    Decisione [shape=diamond]
    Decisione --> Azione1 [label=yes]
    Decisione --> Azione2 [label=no]
    Azione1 [shape=box]
    Azione2 [shape=box]
    Azione1 --> Fine
    Azione2 --> Fine
    Fine [shape=ellipse]

Per generare il diagramma:

    python3 diagram_generator.py diagram.txt -o output/diagramma -f pdf -d LR -t dark

Assicurarsi di avere installato Graphviz e la libreria Python "graphviz".

Graphviz (binari): https://graphviz.org/download/
Libreria Python: pip install graphviz

"""

import argparse
from graphviz import Digraph
import os
import sys


def parse_diagram(lines):
    """Analizza le righe del file e ritorna nodi ed archi con attributi."""
    nodes = {}
    edges = []
    for lineno, line in enumerate(lines, start=1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        # Controlla se la linea definisce un arco
        if '-->' in line:
            parts = line.split('-->', 1)
            if len(parts) != 2:
                print(f"Linea {lineno}: sintassi non valida per l'arco.", file=sys.stderr)
                continue
            src = parts[0].strip()
            rest = parts[1].strip()
            target = rest
            label = None
            # Cerca attributi tra parentesi quadre
            if '[' in rest and rest.endswith(']'):
                attr_part = rest[rest.index('[') + 1:-1]
                target = rest[:rest.index('[')].strip()
                attrs = {}
                for attr in attr_part.split(','):
                    if '=' in attr:
                        key, value = attr.split('=', 1)
                        attrs[key.strip()] = value.strip()
                    else:
                        attrs[attr.strip()] = ''
                label = attrs.get('label')
            edges.append((src, target, label))
            # Aggiungi nodi se non definiti altrove
            nodes.setdefault(src, {})
            nodes.setdefault(target, {})
        else:
            # Definizione di nodo con attributi opzionali
            name = line
            attrs = {}
            if '[' in line and line.endswith(']'):
                name = line[:line.index('[')].strip()
                attr_part = line[line.index('[') + 1:-1]
                for attr in attr_part.split(','):
                    if '=' in attr:
                        key, value = attr.split('=', 1)
                        attrs[key.strip()] = value.strip()
                    else:
                        attrs[attr.strip()] = ''
            nodes[name] = attrs
    return nodes, edges


def generate_graph(nodes, edges, format='png', direction='TB', bgcolor=None, node_shape=None, theme=None):
    """Crea un oggetto Digraph a partire da nodi e archi con le opzioni richieste."""
    dot = Digraph(format=format)
    # Imposta orientamento del diagramma
    if direction:
        dot.attr(rankdir=direction)
    # Imposta colore di sfondo
    if bgcolor:
        dot.attr(bgcolor=bgcolor)
    # Temi predefiniti
    if theme == 'dark':
        dot.attr('node', style='filled', fillcolor='#2e3440', color='#d8dee9', fontcolor='#d8dee9')
        dot.attr('edge', color='#d8dee9')
        dot.attr(bgcolor='#2e3440')
    elif theme == 'light':
        dot.attr('node', style='filled', fillcolor='#ffffff', color='#333333', fontcolor='#333333')
        dot.attr('edge', color='#333333')
    # Aggiungi nodi
    for name, attrs in nodes.items():
        attr_copy = attrs.copy()
        if node_shape and 'shape' not in attr_copy:
            attr_copy['shape'] = node_shape
        dot.node(name, **attr_copy)
    # Aggiungi archi con eventuale etichetta
    for src, tgt, label in edges:
        attr = {}
        if label:
            attr['label'] = label
        dot.edge(src, tgt, **attr)
    return dot


def main():
    parser = argparse.ArgumentParser(description="Genera diagrammi da definizioni con frecce 'A --> B'.")
    parser.add_argument('input', help="File di input con definizioni di nodi e archi.")
    parser.add_argument('-o', '--output', required=True, help="Percorso base del file di output (senza estensione).")
    parser.add_argument('-f', '--format', default='png', help="Formato di output: png, pdf, svg, ecc. (predefinito: png)")
    parser.add_argument('-d', '--direction', default='TB', help="Orientamento: LR, RL, TB, BT (predefinito: TB)")
    parser.add_argument('-b', '--bgcolor', help="Colore di sfondo (es. '#ffffff' o 'lightgrey').")
    parser.add_argument('-s', '--shape', help="Forma predefinita dei nodi: box, ellipse, diamond, ecc.")
    parser.add_argument('-t', '--theme', choices=['dark', 'light'], help="Tema colore predefinito (dark o light).")
    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"File di input '{args.input}' non trovato.", file=sys.stderr)
        sys.exit(1)

    with open(args.input, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    nodes, edges = parse_diagram(lines)

    graph = generate_graph(
        nodes,
        edges,
        format=args.format,
        direction=args.direction,
        bgcolor=args.bgcolor,
        node_shape=args.shape,
        theme=args.theme
    )

    output_path = args.output
    # Il metodo render aggiunge l'estensione in base al formato
    graph.render(output_path, cleanup=True)
    print(f"Diagramma creato: {output_path}.{args.format}")


if __name__ == '__main__':
    main()