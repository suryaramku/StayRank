"""stage 2: personalized pagerank seeded on vector search results."""

import networkx as nx


def personalized_pagerank(G, seed_ids, alpha=0.85):
    """walk the graph starting from seed listings, return authority scores."""
    valid_seeds = [sid for sid in seed_ids if sid in G]

    if not valid_seeds:
        listing_nodes = [n for n, d in G.nodes(data=True) if d.get('type') == 'listing']
        return {lid: 1.0 / len(listing_nodes) for lid in listing_nodes}

    personalization = {sid: 1.0 / len(valid_seeds) for sid in valid_seeds}
    scores = nx.pagerank(G, alpha=alpha, personalization=personalization, weight='weight')

    # only return listing nodes, not reviewers
    return {
        node: score
        for node, score in scores.items()
        if G.nodes[node].get('type') == 'listing'
    }
