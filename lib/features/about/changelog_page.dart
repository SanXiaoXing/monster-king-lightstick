import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_markdown/flutter_markdown.dart';

import '../../shared/widgets/app_top_bar.dart';
import '../../shared/widgets/card_decoration.dart';

/// 更新日志页：渲染项目根目录的 [CHANGELOG.md]（已声明为 asset）。
///
/// 按 `# vX.Y.Z` 版本标题把 CHANGELOG.md 切分成「一个版本一个卡片」：
/// 每个卡片由 版本号 + 日期 头部与 Markdown 正文组成。
/// 发版只需更新 CHANGELOG.md，App 内更新日志自动同步。
class ChangelogPage extends StatefulWidget {
  const ChangelogPage({super.key});

  @override
  State<ChangelogPage> createState() => _ChangelogPageState();
}

class _ChangelogPageState extends State<ChangelogPage> {
  late final Future<String> _changelog;

  @override
  void initState() {
    super.initState();
    _changelog = rootBundle.loadString('CHANGELOG.md');
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;

    return Scaffold(
      appBar: AppTopBar(title: '更新日志'),
      body: FutureBuilder<String>(
        future: _changelog,
        builder: (context, snapshot) {
          if (snapshot.hasData) {
            final blocks = _parseChangelog(snapshot.data!);
            return ListView(
              padding: const EdgeInsets.fromLTRB(20, 20, 20, 40),
              children: [
                for (var i = 0; i < blocks.length; i++) ...[
                  if (i > 0) const SizedBox(height: 20),
                  _VersionCard(block: blocks[i]),
                ],
                const SizedBox(height: 24),
                Center(
                  child: Text(
                    '更多历史版本详见 GitHub Releases',
                    style: TextStyle(
                      color: scheme.onSurfaceVariant,
                      fontSize: 12,
                    ),
                  ),
                ),
              ],
            );
          }
          if (snapshot.hasError) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.error_outline_rounded,
                      color: scheme.error,
                      size: 32,
                    ),
                    const SizedBox(height: 12),
                    Text(
                      '更新日志加载失败，请稍后重试',
                      style: TextStyle(color: scheme.onSurfaceVariant),
                    ),
                  ],
                ),
              ),
            );
          }
          return const Center(child: CircularProgressIndicator());
        },
      ),
    );
  }
}

/// 一个版本块。
class _ReleaseBlock {
  const _ReleaseBlock({
    required this.version,
    required this.date,
    required this.markdown,
  });

  final String version;
  final String date;
  final String markdown;
}

/// 按 `# vX.Y.Z` 版本标题切分 CHANGELOG.md。
///
/// 每个版本标题之后的内容归入该版本块，直到下一个版本标题；
/// 版本标题之前的内容（如 HTML 注释前言）会被忽略。
List<_ReleaseBlock> _parseChangelog(String md) {
  final blocks = <_ReleaseBlock>[];
  final versionRe = RegExp(r'^#\s*v(\d+\.\d+\.\d+)(?:\s*[—-]\s*(.*))?$');
  final lines = md.split('\n');

  var version = '';
  var date = '';
  final current = <String>[];

  void flush() {
    // 去掉块首尾的空白与 --- 分隔线
    while (current.isNotEmpty && _isNoise(current.first)) {
      current.removeAt(0);
    }
    while (current.isNotEmpty && _isNoise(current.last)) {
      current.removeLast();
    }
    if (current.isEmpty || version.isEmpty) {
      // 版本标题之前的前言（HTML 注释等）不渲染
      current.clear();
      return;
    }
    blocks.add(_ReleaseBlock(
      version: version,
      date: date,
      markdown: current.join('\n'),
    ));
    current.clear();
  }

  for (final line in lines) {
    final m = versionRe.firstMatch(line);
    if (m != null) {
      flush();
      version = m.group(1)!;
      date = m.group(2)?.trim() ?? '';
    } else {
      current.add(line);
    }
  }
  flush();
  return blocks;
}

bool _isNoise(String line) {
  final t = line.trim();
  return t.isEmpty || t == '---';
}

/// 版本卡片：版本号 + 日期头部，下方为 Markdown 正文。
class _VersionCard extends StatelessWidget {
  const _VersionCard({required this.block});

  final _ReleaseBlock block;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      decoration: cardDecoration(scheme),
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Text(
                // 解析出的 version 不带 v 前缀（如 1.1.0），展示时补全与 AboutPage 一致
                'v${block.version}',
                style: TextStyle(
                  color: scheme.onSurface,
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                ),
              ),
              const SizedBox(width: 10),
              if (block.date.isNotEmpty)
                Text(
                  block.date,
                  style: TextStyle(
                    color: scheme.onSurfaceVariant,
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                  ),
                ),
            ],
          ),
          const SizedBox(height: 14),
          // MarkdownBody 非滚动变体：按内容撑高卡片，不做内部翻动
          MarkdownBody(
            data: block.markdown,
            selectable: true,
            styleSheet: _markdownStyle(context),
          ),
        ],
      ),
    );
  }
}

/// 卡片内 Markdown 的紧凑样式：标题降级为正文级大小，避免撑爆卡片。
MarkdownStyleSheet _markdownStyle(BuildContext context) {
  final scheme = Theme.of(context).colorScheme;
  return MarkdownStyleSheet.fromTheme(Theme.of(context)).copyWith(
    h1: TextStyle(
      fontSize: 15,
      fontWeight: FontWeight.w800,
      color: scheme.onSurface,
      height: 1.4,
    ),
    h2: TextStyle(
      fontSize: 14,
      fontWeight: FontWeight.w700,
      color: scheme.primary,
      height: 1.4,
    ),
    h3: TextStyle(
      fontSize: 13,
      fontWeight: FontWeight.w700,
      color: scheme.onSurface,
      height: 1.4,
    ),
    p: TextStyle(
      fontSize: 13,
      color: scheme.onSurfaceVariant,
      height: 1.6,
    ),
    listBullet: TextStyle(
      fontSize: 13,
      color: scheme.onSurfaceVariant,
    ),
    listBulletPadding: const EdgeInsets.only(right: 4),
    blockquote: TextStyle(
      fontSize: 13,
      color: scheme.onSurfaceVariant,
      height: 1.6,
    ),
    code: TextStyle(
      fontSize: 12,
      color: scheme.primary,
      backgroundColor: scheme.primaryContainer.withValues(alpha: 0.4),
    ),
  );
}
