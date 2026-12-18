/** Random id that also works over plain HTTP (crypto.randomUUID needs a secure context). */
export const randomId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
