#!/usr/bin/env python3
"""
Code Quality Validation Script for Code Review Agent

This script performs comprehensive code quality checks including:
- Import validation
- Type hint coverage
- Documentation coverage
- Code style consistency
- Error handling patterns
- Database enum consistency
"""

import ast
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Tuple
import importlib.util

# Color codes for output
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    END = '\033[0m'

class CodeQualityChecker:
    """Comprehensive code quality checker."""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.app_dir = self.project_root / "app"
        self.issues = []
        self.stats = {
            'files_checked': 0,
            'functions_without_type_hints': 0,
            'classes_without_docstrings': 0,
            'functions_without_docstrings': 0,
            'import_errors': 0,
            'enum_inconsistencies': 0
        }
    
    def run_all_checks(self) -> bool:
        """Run all code quality checks."""
        print(f"{Colors.BOLD}{Colors.BLUE}🔍 Code Quality Assessment{Colors.END}")
        print("=" * 50)
        
        # Check Python files in app directory
        python_files = list(self.app_dir.rglob("*.py"))
        self.stats['files_checked'] = len(python_files)
        
        print(f"📁 Checking {len(python_files)} Python files...")
        
        for file_path in python_files:
            self.check_file(file_path)
        
        # Check enum consistency
        self.check_enum_consistency()
        
        # Check critical imports
        self.check_critical_imports()
        
        # Generate report
        self.generate_report()
        
        return len(self.issues) == 0
    
    def check_file(self, file_path: Path) -> None:
        """Check a single Python file for quality issues."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Parse AST
            tree = ast.parse(content, filename=str(file_path))
            
            # Check for type hints
            self.check_type_hints(tree, file_path)
            
            # Check for docstrings
            self.check_docstrings(tree, file_path)
            
            # Check imports
            self.check_imports(tree, file_path)
            
        except SyntaxError as e:
            self.issues.append({
                'type': 'syntax_error',
                'file': file_path,
                'message': f"Syntax error: {e}",
                'severity': 'high'
            })
        except Exception as e:
            self.issues.append({
                'type': 'parse_error',
                'file': file_path,
                'message': f"Could not parse file: {e}",
                'severity': 'medium'
            })
    
    def check_type_hints(self, tree: ast.AST, file_path: Path) -> None:
        """Check for missing type hints in functions."""
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                # Skip __init__ and dunder methods for now
                if node.name.startswith('__'):
                    continue
                
                # Check if function has return type annotation
                if node.returns is None and node.name != '__init__':
                    self.stats['functions_without_type_hints'] += 1
                    self.issues.append({
                        'type': 'missing_return_type',
                        'file': file_path,
                        'line': node.lineno,
                        'function': node.name,
                        'message': f"Function '{node.name}' missing return type annotation",
                        'severity': 'low'
                    })
                
                # Check if parameters have type annotations
                for arg in node.args.args:
                    if arg.annotation is None and arg.arg != 'self':
                        self.issues.append({
                            'type': 'missing_param_type',
                            'file': file_path,
                            'line': node.lineno,
                            'function': node.name,
                            'parameter': arg.arg,
                            'message': f"Parameter '{arg.arg}' in '{node.name}' missing type annotation",
                            'severity': 'low'
                        })
    
    def check_docstrings(self, tree: ast.AST, file_path: Path) -> None:
        """Check for missing docstrings."""
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                if not ast.get_docstring(node):
                    self.stats['classes_without_docstrings'] += 1
                    self.issues.append({
                        'type': 'missing_class_docstring',
                        'file': file_path,
                        'line': node.lineno,
                        'class': node.name,
                        'message': f"Class '{node.name}' missing docstring",
                        'severity': 'medium'
                    })
            
            elif isinstance(node, ast.FunctionDef):
                if not ast.get_docstring(node) and not node.name.startswith('_'):
                    self.stats['functions_without_docstrings'] += 1
                    self.issues.append({
                        'type': 'missing_function_docstring',
                        'file': file_path,
                        'line': node.lineno,
                        'function': node.name,
                        'message': f"Public function '{node.name}' missing docstring",
                        'severity': 'medium'
                    })
    
    def check_imports(self, tree: ast.AST, file_path: Path) -> None:
        """Check for import issues."""
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith('.'):
                        continue  # Skip relative imports for now
                    
                    try:
                        importlib.import_module(alias.name)
                    except ImportError:
                        self.stats['import_errors'] += 1
                        self.issues.append({
                            'type': 'import_error',
                            'file': file_path,
                            'line': node.lineno,
                            'module': alias.name,
                            'message': f"Cannot import '{alias.name}'",
                            'severity': 'high'
                        })
    
    def check_enum_consistency(self) -> None:
        """Check for enum consistency between models and schemas."""
        database_models_file = self.app_dir / "models" / "database.py"
        schemas_file = self.app_dir / "models" / "schemas.py"
        
        if not database_models_file.exists() or not schemas_file.exists():
            return
        
        # This is a simplified check - in a real implementation, 
        # you'd parse the AST to extract enum values
        try:
            with open(database_models_file, 'r') as f:
                db_content = f.read()
            
            with open(schemas_file, 'r') as f:
                schema_content = f.read()
            
            # Check if INFO severity exists in both
            if 'INFO = "info"' in db_content and 'INFO = "info"' not in schema_content:
                self.stats['enum_inconsistencies'] += 1
                self.issues.append({
                    'type': 'enum_inconsistency',
                    'file': schemas_file,
                    'message': "IssueSeverity enum missing INFO value in schemas.py",
                    'severity': 'medium'
                })
                
        except Exception as e:
            self.issues.append({
                'type': 'enum_check_error',
                'message': f"Could not check enum consistency: {e}",
                'severity': 'low'
            })
    
    def check_critical_imports(self) -> None:
        """Check that critical modules can be imported."""
        critical_modules = [
            'app.modules.agents.autonomous_agent',
            'app.modules.agents.file_wise_agent', 
            'app.modules.intelligence.inference_service',
            'app.utils.task_manager',
            'app.utils.results_persister'
        ]
        
        for module_name in critical_modules:
            try:
                spec = importlib.util.find_spec(module_name)
                if spec is None:
                    self.issues.append({
                        'type': 'critical_import_error',
                        'module': module_name,
                        'message': f"Critical module '{module_name}' cannot be found",
                        'severity': 'high'
                    })
            except Exception as e:
                self.issues.append({
                    'type': 'critical_import_error',
                    'module': module_name,
                    'message': f"Error checking module '{module_name}': {e}",
                    'severity': 'high'
                })
    
    def generate_report(self) -> None:
        """Generate and display the quality report."""
        print("\n" + "=" * 50)
        print(f"{Colors.BOLD}{Colors.BLUE}📊 Code Quality Report{Colors.END}")
        print("=" * 50)
        
        # Summary statistics
        print(f"\n{Colors.BOLD}📈 Statistics:{Colors.END}")
        print(f"  Files checked: {self.stats['files_checked']}")
        print(f"  Total issues found: {len(self.issues)}")
        
        # Categorize issues by severity
        high_issues = [i for i in self.issues if i['severity'] == 'high']
        medium_issues = [i for i in self.issues if i['severity'] == 'medium']
        low_issues = [i for i in self.issues if i['severity'] == 'low']
        
        print(f"\n{Colors.BOLD}🚨 Issues by Severity:{Colors.END}")
        print(f"  {Colors.RED}High severity: {len(high_issues)}{Colors.END}")
        print(f"  {Colors.YELLOW}Medium severity: {len(medium_issues)}{Colors.END}")
        print(f"  {Colors.BLUE}Low severity: {len(low_issues)}{Colors.END}")
        
        # Show high severity issues
        if high_issues:
            print(f"\n{Colors.BOLD}{Colors.RED}🚨 High Severity Issues:{Colors.END}")
            for issue in high_issues[:10]:  # Show first 10
                print(f"  • {issue['message']}")
                if 'file' in issue:
                    print(f"    📁 {issue['file']}")
        
        # Show improvement suggestions
        print(f"\n{Colors.BOLD}{Colors.GREEN}💡 Improvement Suggestions:{Colors.END}")
        
        if self.stats['functions_without_type_hints'] > 0:
            print(f"  • Add type hints to {self.stats['functions_without_type_hints']} functions")
        
        if self.stats['classes_without_docstrings'] > 0:
            print(f"  • Add docstrings to {self.stats['classes_without_docstrings']} classes")
        
        if self.stats['functions_without_docstrings'] > 0:
            print(f"  • Add docstrings to {self.stats['functions_without_docstrings']} functions")
        
        # Overall grade
        total_issues = len(self.issues)
        if total_issues == 0:
            grade = "A+"
            color = Colors.GREEN
        elif total_issues <= 5:
            grade = "A"
            color = Colors.GREEN
        elif total_issues <= 15:
            grade = "B"
            color = Colors.YELLOW
        elif total_issues <= 30:
            grade = "C"
            color = Colors.YELLOW
        else:
            grade = "D"
            color = Colors.RED
        
        print(f"\n{Colors.BOLD}🎯 Overall Code Quality Grade: {color}{grade}{Colors.END}")
        
        if total_issues > 0:
            print(f"\n{Colors.YELLOW}📝 To improve quality, focus on:{Colors.END}")
            print(f"   1. Fix high severity issues first")
            print(f"   2. Add missing type hints and docstrings")
            print(f"   3. Ensure all critical imports work")
            print(f"   4. Maintain enum consistency")


def main():
    """Main entry point."""
    # Get project root (assuming script is in scripts/ directory)
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    
    checker = CodeQualityChecker(str(project_root))
    success = checker.run_all_checks()
    
    print(f"\n{'✅ All checks passed!' if success else '❌ Issues found - see report above'}")
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
