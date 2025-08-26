#!/usr/bin/env python3
"""Interactive filter that asks for vendor=HP etc and creates output at sibling level."""
from __future__ import annotations
import sys
import os

def ask_filters():
    """Ask for common filters (vendor=HP, etc) interactively."""
    filters = []
    conditions = []
    
    while True:
        print("¿Propiedad a filtrar?")
        prop = input("> ").strip()
        if not prop:
            break
            
        print("¿Valor(es)? (separa por coma para varios)")
        values = input("> ").strip()
        values = [v.strip() for v in values.split(",")]
        
        conditions.append((prop, values))
        
        print("Combinador con la siguiente condición (AND / OR / FIN)")
        combiner = input("> ").strip().upper()
        if combiner == "FIN":
            break
            
    print("\nResumen del filtro:")
    for i, (prop, values) in enumerate(conditions, 1):
        if len(values) == 1:
            print(f"  {i}) {prop} = {values[0]!r}")
        else:
            print(f"  {i}) {prop} IN {values!r}")
            
        if i < len(conditions):
            print("  AND")
            
    print("\n¿Aplicar filtro ahora? (S/N)")
    confirm = input("> ").strip().upper()
    if confirm != "S":
        print("Filtrado cancelado")
        sys.exit(0)
        
    return [f"{prop}={value}" for prop, values in conditions for value in values]

if __name__ == '__main__':
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        if script_dir not in sys.path:
            sys.path.insert(0, script_dir)
        
        import sys
        if len(sys.argv) < 3:
            print("Error: Debe especificar --test-dir")
            sys.exit(1)
        
        # Get filters interactively
        filters = ask_filters()
        
            # Forward to headless with collected filters
        from filter_local_headless import main
        # Add each filter with its own --cond argument
        new_args = []
        for f in filters:
            new_args.extend(['--cond', f])
        sys.argv.extend(new_args)
        main()
    except Exception as e:
        print(f"Error running filter: {e}")
        sys.exit(1)
