/** The last one is the one in front. */
export function bringToFront(order: string[], id: string): string[] {
  return order.includes(id) ? [...order.filter((other) => other !== id), id] : order;
}
