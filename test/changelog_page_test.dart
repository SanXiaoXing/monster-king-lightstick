import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:wanshou/features/about/changelog_page.dart';

void main() {
  testWidgets('更新日志页：从 CHANGELOG.md 渲染版本卡片', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: ChangelogPage()));
    // 等 FutureBuilder 完成 asset 加载
    await tester.pumpAndSettle();

    // 两个版本各一张卡片
    expect(find.text('v1.1.0'), findsOneWidget);
    expect(find.text('v1.0.0'), findsOneWidget);
    // v1.1.0 的分类标题与内容要点
    expect(find.text('🐛 修复'), findsOneWidget);
    expect(find.textContaining('解决录音时音乐播放中断问题'), findsOneWidget);
  });
}
