import { useMutation, useQueryClient } from "@tanstack/react-query";

/** A mutation that asks for confirmation first and refreshes the given queries afterwards. */
export function useConfirmAction<T>(fn: (arg: T) => Promise<unknown>, invalidate: unknown[][]) {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: fn,
    onSuccess: () => Promise.all(invalidate.map((queryKey) => queryClient.invalidateQueries({ queryKey }))),
  });
  return {
    ...mutation,
    run: (arg: T, message: string) => {
      if (window.confirm(message)) mutation.mutate(arg);
    },
  };
}
