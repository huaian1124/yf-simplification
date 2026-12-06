import { readFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

export const name = 'dsh-yf-simplification';
export const inject = ['skills'];

export function apply(ctx) {
  const path = fileURLToPath(new URL('./SKILL.md', import.meta.url));
  const raw = readFileSync(path, 'utf8');
  const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/.exec(raw);
  // shortcut: 当前技能使用单行标量，改用多行元数据时升级为完整 YAML 解析。
  const skillName = frontmatter?.[1].match(/^name: (.+)$/m)?.[1];
  const description = frontmatter?.[1].match(/^description: (.+)$/m)?.[1];
  const content = frontmatter?.[2].trim();
  if (skillName !== 'yf-simplification' || !description || !content) {
    throw new Error('yf-simplification 的 SKILL.md 缺少有效的元数据或正文。');
  }
  ctx.skills.register({
    name: skillName,
    description,
    path,
    source: 'runtime',
    resourceBase: { kind: 'directory', path: dirname(path) },
    content,
  });
}
