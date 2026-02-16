import random
from config_space import random_individual, mutate, crossover
from fitness import evaluate_strategy


POPULATION_SIZE = 20
GENERATIONS = 10
ELITE_RATIO = 0.2


def evolve():

    # === Generación inicial ===
    population = [random_individual() for _ in range(POPULATION_SIZE)]

    best_overall = None
    best_fitness = 0

    for generation in range(GENERATIONS):

        print(f"\n=== GENERATION {generation + 1} ===")

        scored_population = []

        for individual in population:
            fitness = evaluate_strategy(individual)
            scored_population.append((individual, fitness))

        # Ordenar por fitness
        scored_population.sort(key=lambda x: x[1], reverse=True)

        best_gen_individual, best_gen_fitness = scored_population[0]

        print("Best fitness this generation:", best_gen_fitness)
        print("Best params:", best_gen_individual)

        if best_gen_fitness > best_fitness:
            best_fitness = best_gen_fitness
            best_overall = best_gen_individual

        # Selección de élite
        elite_count = int(POPULATION_SIZE * ELITE_RATIO)
        elites = [ind for ind, fit in scored_population[:elite_count]]

        # Crear nueva generación
        new_population = elites.copy()

        while len(new_population) < POPULATION_SIZE:

            parent1 = random.choice(elites)
            parent2 = random.choice(elites)

            child = crossover(parent1, parent2)
            child = mutate(child)

            new_population.append(child)

        population = new_population

    print("\n=== BEST OVERALL ===")
    print("Fitness:", best_fitness)
    print("Params:", best_overall)


if __name__ == "__main__":
    evolve()
