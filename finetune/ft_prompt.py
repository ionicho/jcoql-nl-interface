"""
ft_prompt.py - prompt BREVE per il modello addestrato ("tuned")

E' il SINGOLO punto che definisce il formato del prompt del modello con fine-tuning. Lo usano
sia il generatore del dataset (ft_gen*.py), sia il backend (modalita' di prompt 'tuned'): in
questo modo il formato visto in addestramento e quello usato nell'applicazione coincidono.
Se i due formati divergessero il modello riceverebbe, all'uso, un prompt diverso da quello
con cui e' stato addestrato e la qualita' delle query calerebbe.

ATTENZIONE: format_schema_compact() e' la STESSA logica di _format_schema_compact in main.py.
Se la si cambia li' va cambiata anche qui, e il modello va riaddestrato con il nuovo formato.

Il prompt e' volutamente corto (niente grammatica, niente esempi RAG): le regole di J-CO-QL+
sono state imparate dal modello durante il training, quindi bastano la richiesta e lo schema.
"""

# Converte lo schema di un database in testo compatto, UNA riga per collezione:
#   nomeCollezione: .campo1:tipo (es. 'valore'), .campo2:tipo, ...
# 'schema' e' il dizionario prodotto dalla scoperta dello schema (collezione -> campi -> tipi/esempi).
def format_schema_compact(schema: dict) -> str:
    lines = []
    for coll_name, coll_data in (schema or {}).items():
        fields = coll_data.get('fields', {}) if isinstance(coll_data, dict) else {}
        parts = []
        # Tipo del campo: ARRAY se e' un array; altrimenti i tipi trovati uniti da '/' (es. string/null).
        for field_name, info in fields.items():
            types = info.get('types', []) if isinstance(info, dict) else []
            type_str = 'ARRAY' if 'array' in types else ('/'.join(sorted(types)) if types else 'unknown')   # sorted: l'ordine di un set cambia a ogni avvio di Python
            item = f".{field_name}:{type_str}"
            # Per i soli campi stringa si aggiunge un esempio di valore, ma solo se corto (<= 24 caratteri):
            # serve al modello per scrivere i valori nei filtri (maiuscole, forma esatta) senza gonfiare il prompt.
            if isinstance(info, dict) and 'string' in types and 'array' not in types:
                ex = [str(e) for e in (info.get('examples') or []) if e is not None]
                if ex and len(ex[0]) <= 24:
                    item += f" (es. '{ex[0]}')"
            parts.append(item)
        lines.append(f"{coll_name}: " + ", ".join(parts))
    return "\n".join(lines)


# Costruisce il prompt completo: istruzione, database, elenco delle collezioni, schema compatto e richiesta.
def build_tuned_prompt(db_name: str, schema: dict, nl_query: str) -> str:
    collections_str = ", ".join(schema.keys()) if schema else "nessuna"
    # Il testo deve restare identico a quello usato in addestramento: anche una parola diversa conta.
    return (
        "Traduci la richiesta in una query JCoQL+ per MongoDB. Rispondi SOLO con la query.\n"
        f"DATABASE CORRENTE: {db_name}\n"
        f"COLLEZIONI DISPONIBILI: {collections_str}\n"
        f"SCHEMA (una riga per collezione):\n{format_schema_compact(schema)}\n"
        f"RICHIESTA: \"{nl_query}\"\n"
    )
