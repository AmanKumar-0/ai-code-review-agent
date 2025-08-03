"""Tree-sitter based code parser for multiple programming languages."""

import tree_sitter_languages as tsl
from tree_sitter import Language, Parser, Node
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
import structlog

logger = structlog.get_logger(__name__)


class SupportedLanguage(Enum):
    """Supported programming languages for parsing."""
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    GO = "go"
    RUST = "rust"
    CPP = "cpp"
    C = "c"


@dataclass
class CodeEntity:
    """Represents a code entity (function, class, variable, etc.)."""
    name: str
    type: str  # function, class, variable, import, etc.
    start_line: int
    end_line: int
    start_column: int
    end_column: int
    content: str
    parent: Optional[str] = None
    children: List[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.children is None:
            self.children = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ParsedFile:
    """Represents a parsed source code file."""
    file_path: str
    language: SupportedLanguage
    content: str
    entities: List[CodeEntity]
    imports: List[CodeEntity]
    errors: List[str]
    metadata: Dict[str, Any]
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.metadata is None:
            self.metadata = {}


class TreeSitterParser:
    """Tree-sitter based code parser with support for multiple languages."""
    
    def __init__(self):
        """Initialize the parser with supported languages."""
        self.parsers: Dict[SupportedLanguage, Parser] = {}
        self.languages: Dict[SupportedLanguage, Language] = {}
        self._initialize_parsers()
    
    def _initialize_parsers(self):
        """Initialize parsers for all supported languages."""
        language_mapping = {
            SupportedLanguage.PYTHON: "python",
            SupportedLanguage.JAVASCRIPT: "javascript",
            SupportedLanguage.TYPESCRIPT: "typescript",
            SupportedLanguage.JAVA: "java",
            SupportedLanguage.GO: "go",
            SupportedLanguage.RUST: "rust",
            SupportedLanguage.CPP: "cpp",
            SupportedLanguage.C: "c",
        }
        
        for lang_enum, lang_name in language_mapping.items():
            try:
                language = tsl.get_language(lang_name)
                parser = Parser()
                parser.set_language(language)
                
                self.languages[lang_enum] = language
                self.parsers[lang_enum] = parser
                
                logger.debug(f"Initialized parser for {lang_name}")
                
            except Exception as e:
                logger.warning(f"Failed to initialize parser for {lang_name}: {e}")
                continue
    
    def detect_language(self, file_path: str) -> Optional[SupportedLanguage]:
        """Detect programming language from file extension."""
        extension_mapping = {
            ".py": SupportedLanguage.PYTHON,
            ".js": SupportedLanguage.JAVASCRIPT,
            ".jsx": SupportedLanguage.JAVASCRIPT,
            ".ts": SupportedLanguage.TYPESCRIPT,
            ".tsx": SupportedLanguage.TYPESCRIPT,
            ".java": SupportedLanguage.JAVA,
            ".go": SupportedLanguage.GO,
            ".rs": SupportedLanguage.RUST,
            ".cpp": SupportedLanguage.CPP,
            ".cc": SupportedLanguage.CPP,
            ".cxx": SupportedLanguage.CPP,
            ".c": SupportedLanguage.C,
            ".h": SupportedLanguage.C,
            ".hpp": SupportedLanguage.CPP,
        }
        
        for ext, lang in extension_mapping.items():
            if file_path.lower().endswith(ext):
                return lang
        
        return None
    
    def parse_file(self, file_path: str, content: str) -> ParsedFile:
        """Parse a source code file and extract entities."""
        language = self.detect_language(file_path)
        
        if not language or language not in self.parsers:
            return ParsedFile(
                file_path=file_path,
                language=language,
                content=content,
                entities=[],
                imports=[],
                errors=[f"Unsupported language: {language}"],
                metadata={}
            )
        
        try:
            parser = self.parsers[language]
            tree = parser.parse(content.encode('utf-8'))
            
            entities = self._extract_entities(tree.root_node, content, language)
            imports = [entity for entity in entities if entity.type == "import"]
            other_entities = [entity for entity in entities if entity.type != "import"]
            
            return ParsedFile(
                file_path=file_path,
                language=language,
                content=content,
                entities=other_entities,
                imports=imports,
                errors=[],
                metadata={
                    "total_lines": len(content.splitlines()),
                    "total_entities": len(entities),
                    "has_syntax_errors": tree.root_node.has_error,
                }
            )
            
        except Exception as e:
            logger.error(f"Failed to parse file {file_path}: {e}")
            return ParsedFile(
                file_path=file_path,
                language=language,
                content=content,
                entities=[],
                imports=[],
                errors=[str(e)],
                metadata={}
            )
    
    def _extract_entities(self, root_node: Node, content: str, language: SupportedLanguage) -> List[CodeEntity]:
        """Extract code entities from the AST."""
        entities = []
        content_lines = content.splitlines()
        
        # Language-specific entity extraction
        if language == SupportedLanguage.PYTHON:
            entities.extend(self._extract_python_entities(root_node, content_lines))
        elif language in [SupportedLanguage.JAVASCRIPT, SupportedLanguage.TYPESCRIPT]:
            entities.extend(self._extract_js_entities(root_node, content_lines))
        elif language == SupportedLanguage.JAVA:
            entities.extend(self._extract_java_entities(root_node, content_lines))
        else:
            # Generic extraction for other languages
            entities.extend(self._extract_generic_entities(root_node, content_lines))
        
        return entities
    
    def _extract_python_entities(self, node: Node, content_lines: List[str]) -> List[CodeEntity]:
        """Extract Python-specific entities."""
        entities = []
        
        def traverse(node: Node, parent_name: Optional[str] = None):
            entity = None
            
            if node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    entity = self._create_entity(
                        name=name_node.text.decode('utf-8'),
                        entity_type="function",
                        node=node,
                        content_lines=content_lines,
                        parent=parent_name
                    )
            
            elif node.type == "class_definition":
                name_node = node.child_by_field_name("name")
                if name_node:
                    entity = self._create_entity(
                        name=name_node.text.decode('utf-8'),
                        entity_type="class",
                        node=node,
                        content_lines=content_lines,
                        parent=parent_name
                    )
            
            elif node.type == "import_statement" or node.type == "import_from_statement":
                entity = self._create_entity(
                    name=node.text.decode('utf-8'),
                    entity_type="import",
                    node=node,
                    content_lines=content_lines,
                    parent=parent_name
                )
            
            if entity:
                entities.append(entity)
                current_parent = entity.name if entity.type in ["class", "function"] else parent_name
            else:
                current_parent = parent_name
            
            # Recursively traverse children
            for child in node.children:
                traverse(child, current_parent)
        
        traverse(node)
        return entities
    
    def _extract_js_entities(self, node: Node, content_lines: List[str]) -> List[CodeEntity]:
        """Extract JavaScript/TypeScript entities."""
        entities = []
        
        def traverse(node: Node, parent_name: Optional[str] = None):
            entity = None
            
            if node.type in ["function_declaration", "function_expression", "arrow_function"]:
                name_node = node.child_by_field_name("name")
                name = name_node.text.decode('utf-8') if name_node else "anonymous"
                entity = self._create_entity(
                    name=name,
                    entity_type="function",
                    node=node,
                    content_lines=content_lines,
                    parent=parent_name
                )
            
            elif node.type == "class_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    entity = self._create_entity(
                        name=name_node.text.decode('utf-8'),
                        entity_type="class",
                        node=node,
                        content_lines=content_lines,
                        parent=parent_name
                    )
            
            elif node.type in ["import_statement", "import_declaration"]:
                entity = self._create_entity(
                    name=node.text.decode('utf-8'),
                    entity_type="import",
                    node=node,
                    content_lines=content_lines,
                    parent=parent_name
                )
            
            if entity:
                entities.append(entity)
                current_parent = entity.name if entity.type in ["class", "function"] else parent_name
            else:
                current_parent = parent_name
            
            # Recursively traverse children
            for child in node.children:
                traverse(child, current_parent)
        
        traverse(node)
        return entities
    
    def _extract_java_entities(self, node: Node, content_lines: List[str]) -> List[CodeEntity]:
        """Extract Java entities."""
        entities = []
        
        def traverse(node: Node, parent_name: Optional[str] = None):
            entity = None
            
            if node.type == "method_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    entity = self._create_entity(
                        name=name_node.text.decode('utf-8'),
                        entity_type="method",
                        node=node,
                        content_lines=content_lines,
                        parent=parent_name
                    )
            
            elif node.type == "class_declaration":
                name_node = node.child_by_field_name("name")
                if name_node:
                    entity = self._create_entity(
                        name=name_node.text.decode('utf-8'),
                        entity_type="class",
                        node=node,
                        content_lines=content_lines,
                        parent=parent_name
                    )
            
            elif node.type == "import_declaration":
                entity = self._create_entity(
                    name=node.text.decode('utf-8'),
                    entity_type="import",
                    node=node,
                    content_lines=content_lines,
                    parent=parent_name
                )
            
            if entity:
                entities.append(entity)
                current_parent = entity.name if entity.type in ["class", "method"] else parent_name
            else:
                current_parent = parent_name
            
            # Recursively traverse children
            for child in node.children:
                traverse(child, current_parent)
        
        traverse(node)
        return entities
    
    def _extract_generic_entities(self, node: Node, content_lines: List[str]) -> List[CodeEntity]:
        """Generic entity extraction for unsupported languages."""
        entities = []
        
        def traverse(node: Node):
            # Extract any node that looks like a definition
            if any(keyword in node.type for keyword in ["function", "class", "method", "declaration"]):
                entity = self._create_entity(
                    name=node.text.decode('utf-8')[:50],  # Truncate long names
                    entity_type=node.type,
                    node=node,
                    content_lines=content_lines
                )
                entities.append(entity)
            
            # Recursively traverse children
            for child in node.children:
                traverse(child)
        
        traverse(node)
        return entities
    
    def _create_entity(self, name: str, entity_type: str, node: Node, content_lines: List[str], parent: Optional[str] = None) -> CodeEntity:
        """Create a CodeEntity from a tree-sitter node."""
        start_line = node.start_point[0]
        end_line = node.end_point[0]
        start_column = node.start_point[1]
        end_column = node.end_point[1]
        
        # Extract content
        if start_line == end_line:
            content = content_lines[start_line][start_column:end_column] if start_line < len(content_lines) else ""
        else:
            content_parts = []
            for i in range(start_line, min(end_line + 1, len(content_lines))):
                if i == start_line:
                    content_parts.append(content_lines[i][start_column:])
                elif i == end_line:
                    content_parts.append(content_lines[i][:end_column])
                else:
                    content_parts.append(content_lines[i])
            content = "\n".join(content_parts)
        
        return CodeEntity(
            name=name,
            type=entity_type,
            start_line=start_line + 1,  # 1-indexed for user display
            end_line=end_line + 1,
            start_column=start_column + 1,
            end_column=end_column + 1,
            content=content,
            parent=parent,
            metadata={
                "node_type": node.type,
                "has_error": node.has_error,
                "byte_range": (node.start_byte, node.end_byte),
            }
        )
