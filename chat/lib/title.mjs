export function validTitle(title) {
  return typeof title === "string" && !!title.trim() && title.length <= 80 && !/[\r\n\0\u2028\u2029]/.test(title);
}
