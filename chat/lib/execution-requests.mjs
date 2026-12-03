// Coordinate polling with the POST that starts a new execution.
export function createExecutionRequests(onUpdate) {
  let generation = 0;
  let issued = 0;
  let applied = 0;
  let starting = false;
  let stopped = false;

  return {
    async update(fetchExecution) {
      if (stopped || starting) return;
      const currentGeneration = generation;
      const sequence = ++issued;
      try {
        const value = await fetchExecution();
        if (!stopped && !starting && currentGeneration === generation && sequence > applied) {
          applied = sequence;
          onUpdate(value);
        }
      } catch (error) {
        if (!stopped && !starting && currentGeneration === generation && sequence > applied) {
          applied = sequence;
          throw error;
        }
      }
    },
    async start(startExecution) {
      if (stopped || starting) throw new Error("Acompanhamento indisponível.");
      starting = true;
      generation++;
      try {
        const value = await startExecution();
        if (!stopped) onUpdate(value);
      } finally {
        starting = false;
      }
    },
    stop() {
      stopped = true;
      generation++;
    },
  };
}
