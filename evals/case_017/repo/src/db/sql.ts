export class SqlFragment {
  constructor(
    readonly text: string,
    readonly params: unknown[],
  ) {}

  async rows<T>(): Promise<T[]> {
    const { rows } = await pool.query(this.text, this.params);
    return rows as T[];
  }
}

/**
 * Tagged template for building parameterised SQL.
 *
 * Interpolated values are never written into the statement text. Each one is
 * pushed onto the parameter array and replaced by a numbered placeholder, so
 * caller-supplied data cannot alter the structure of the query.
 *
 * An interpolated SqlFragment is spliced in rather than parameterised, with
 * its placeholders renumbered, so fragments compose without losing safety.
 */
export function sql(strings: TemplateStringsArray, ...values: unknown[]): SqlFragment {
  let text = "";
  const params: unknown[] = [];

  strings.forEach((chunk, index) => {
    text += chunk;
    if (index >= values.length) {
      return;
    }

    const value = values[index];
    if (value instanceof SqlFragment) {
      text += value.text.replace(/\$(\d+)/g, (_, n) => `$${params.length + Number(n)}`);
      params.push(...value.params);
      return;
    }

    params.push(value);
    text += `$${params.length}`;
  });

  return new SqlFragment(text, params);
}
