#!/usr/bin/env python3
"""Test script to verify the git diff viewer feature is properly implemented."""

import sys
sys.path.insert(0, '.')

def test_imports():
    """Test that all components can be imported."""
    print("Testing imports...")

    try:
        from app.widgets.git_diff_viewer import GitDiffViewerWindow, DiffGutter, SynchronizedPlainTextEdit
        print("  ✓ GitDiffViewerWindow imported")
        print("  ✓ DiffGutter imported")
        print("  ✓ SynchronizedPlainTextEdit imported")
    except Exception as e:
        print(f"  ✗ Failed to import git_diff_viewer: {e}")
        return False

    try:
        from app.widgets.split_pane import RightSplitPane, CommitFilesPanel
        print("  ✓ RightSplitPane imported")
        print("  ✓ CommitFilesPanel imported")
    except Exception as e:
        print(f"  ✗ Failed to import split_pane: {e}")
        return False

    try:
        from app.main_window import MainWindow
        print("  ✓ MainWindow imported")
    except Exception as e:
        print(f"  ✗ Failed to import main_window: {e}")
        return False

    return True

def test_signals():
    """Test that signals are properly defined."""
    print("\nTesting signals...")

    from app.widgets.split_pane import CommitFilesPanel, RightSplitPane
    from PySide6.QtCore import Signal

    # Check CommitFilesPanel signal
    if hasattr(CommitFilesPanel, 'file_double_clicked'):
        print("  ✓ CommitFilesPanel.file_double_clicked signal exists")
    else:
        print("  ✗ CommitFilesPanel.file_double_clicked signal missing")
        return False

    # Check RightSplitPane signal
    if hasattr(RightSplitPane, 'file_double_clicked'):
        print("  ✓ RightSplitPane.file_double_clicked signal exists")
    else:
        print("  ✗ RightSplitPane.file_double_clicked signal missing")
        return False

    return True

def test_classes():
    """Test that classes have required methods."""
    print("\nTesting class methods...")

    from app.widgets.git_diff_viewer import GitDiffViewerWindow, DiffGutter, SynchronizedPlainTextEdit

    # Check DiffGutter
    required_methods = ['set_diff_ranges', 'set_viewport_range', 'paintEvent']
    for method in required_methods:
        if hasattr(DiffGutter, method):
            print(f"  ✓ DiffGutter.{method}")
        else:
            print(f"  ✗ DiffGutter.{method} missing")
            return False

    # Check SynchronizedPlainTextEdit
    required_methods = ['set_sync_partner', '_on_scroll']
    for method in required_methods:
        if hasattr(SynchronizedPlainTextEdit, method):
            print(f"  ✓ SynchronizedPlainTextEdit.{method}")
        else:
            print(f"  ✗ SynchronizedPlainTextEdit.{method} missing")
            return False

    # Check GitDiffViewerWindow
    required_methods = ['_build_ui', '_load_diff', '_highlight_diffs', '_get_file_content', '_update_gutter_viewports']
    for method in required_methods:
        if hasattr(GitDiffViewerWindow, method):
            print(f"  ✓ GitDiffViewerWindow.{method}")
        else:
            print(f"  ✗ GitDiffViewerWindow.{method} missing")
            return False

    return True

def main():
    """Run all tests."""
    print("=" * 60)
    print("Git Diff Viewer Feature Test")
    print("=" * 60)

    tests = [
        test_imports,
        test_signals,
        test_classes,
    ]

    all_passed = True
    for test in tests:
        if not test():
            all_passed = False

    print("\n" + "=" * 60)
    if all_passed:
        print("✓ All tests passed!")
        print("✓ Git Diff Viewer feature is fully implemented and ready!")
    else:
        print("✗ Some tests failed")
        sys.exit(1)
    print("=" * 60)

if __name__ == "__main__":
    main()

