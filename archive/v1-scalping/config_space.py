import random

# ===== RANGOS PERMITIDOS =====

PARAM_RANGES = {
    "adx_threshold": (25, 40),
    "atr_stop_multiplier": (1.2, 2.0),
    "rr_target_multiplier": (2.0, 3.5),
    "breakout_window": (15, 40),           # INT
    "compression_lookback": (30, 80),      # INT
}


INT_PARAMS = ["breakout_window", "compression_lookback"]


# ===== GENERAR INDIVIDUO ALEATORIO =====

def random_individual():

    individual = {}

    for key, (low, high) in PARAM_RANGES.items():

        if key in INT_PARAMS:
            individual[key] = random.randint(int(low), int(high))
        else:
            individual[key] = random.uniform(low, high)

    return individual


# ===== MUTACIÓN CONTROLADA =====

def mutate(individual, mutation_rate=0.2):

    new_individual = individual.copy()

    for key, (low, high) in PARAM_RANGES.items():

        if random.random() < mutation_rate:

            span = high - low

            if key in INT_PARAMS:
                mutation_strength = max(1, int(span * 0.1))
                new_value = new_individual[key] + random.randint(-mutation_strength, mutation_strength)
                new_value = int(max(low, min(high, new_value)))
            else:
                mutation_strength = span * 0.1
                new_value = new_individual[key] + random.uniform(-mutation_strength, mutation_strength)
                new_value = max(low, min(high, new_value))

            new_individual[key] = new_value

    return new_individual


# ===== CRUCE ENTRE DOS INDIVIDUOS =====

def crossover(parent1, parent2):

    child = {}

    for key in PARAM_RANGES.keys():

        if random.random() < 0.5:
            child[key] = parent1[key]
        else:
            child[key] = parent2[key]

    return child
