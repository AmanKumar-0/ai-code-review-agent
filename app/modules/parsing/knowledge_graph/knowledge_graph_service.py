"""Knowledge graph service for code relationship analysis."""

from neo4j import GraphDatabase
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import structlog

from app.core.config import settings
from app.modules.parsing.tree_sitter_parser import ParsedFile, CodeEntity

logger = structlog.get_logger(__name__)


@dataclass
class CodeRelationship:
    """Represents a relationship between code entities."""
    source: str
    target: str
    relationship_type: str
    properties: Dict[str, Any]


@dataclass
class GraphNode:
    """Represents a node in the knowledge graph."""
    id: str
    labels: List[str]
    properties: Dict[str, Any]


class KnowledgeGraphService:
    """Service for managing code knowledge graph in Neo4j."""
    
    def __init__(self):
        """Initialize the knowledge graph service."""
        self.driver = None
        self._connect()
    
    def _connect(self):
        """Establish connection to Neo4j database."""
        try:
            self.driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            
            # Test connection
            with self.driver.session() as session:
                session.run("RETURN 1")
            
            # Initialize database schema
            self._initialize_schema()
            
            logger.info("Connected to Neo4j knowledge graph")
            
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self.driver = None
    
    def _initialize_schema(self):
        """Initialize database constraints and indexes."""
        if not self.driver:
            return
            
        try:
            with self.driver.session() as session:
                # Create constraints for unique IDs
                constraints = [
                    "CREATE CONSTRAINT file_id IF NOT EXISTS FOR (f:File) REQUIRE f.id IS UNIQUE",
                    "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:CodeEntity) REQUIRE e.id IS UNIQUE",
                ]
                
                # Create indexes for better query performance
                indexes = [
                    "CREATE INDEX file_pr_id IF NOT EXISTS FOR (f:File) ON (f.pr_id)",
                    "CREATE INDEX entity_pr_id IF NOT EXISTS FOR (e:CodeEntity) ON (e.pr_id)",
                    "CREATE INDEX entity_name IF NOT EXISTS FOR (e:CodeEntity) ON (e.name)",
                    "CREATE INDEX entity_type IF NOT EXISTS FOR (e:CodeEntity) ON (e.type)",
                ]
                
                for constraint in constraints:
                    try:
                        session.run(constraint)
                    except Exception as e:
                        logger.debug(f"Constraint may already exist: {e}")
                
                for index in indexes:
                    try:
                        session.run(index)
                    except Exception as e:
                        logger.debug(f"Index may already exist: {e}")
                        
        except Exception as e:
            logger.warning(f"Failed to initialize schema: {e}")
    
    def close(self):
        """Close the Neo4j connection."""
        if self.driver:
            self.driver.close()
    
    def create_file_graph(self, parsed_file: ParsedFile, pr_id: str) -> bool:
        """Create knowledge graph nodes and relationships for a parsed file."""
        if not self.driver:
            logger.warning("No Neo4j connection available")
            return False
        
        try:
            with self.driver.session() as session:
                # Create file node
                file_node_id = f"file:{parsed_file.file_path}"
                session.run(
                    """
                    MERGE (f:File {id: $file_id})
                    SET f.path = $path,
                        f.language = $language,
                        f.total_lines = $total_lines,
                        f.pr_id = $pr_id,
                        f.updated_at = datetime()
                    """,
                    file_id=file_node_id,
                    path=parsed_file.file_path,
                    language=parsed_file.language.value if parsed_file.language else "unknown",
                    total_lines=parsed_file.metadata.get("total_lines", 0),
                    pr_id=pr_id
                )
                
                # Create entity nodes and relationships
                for entity in parsed_file.entities + parsed_file.imports:
                    self._create_entity_node(session, entity, file_node_id, pr_id)
                
                # Create relationships between entities
                self._create_entity_relationships(session, parsed_file.entities, file_node_id)
                
                logger.debug(f"Created knowledge graph for file: {parsed_file.file_path}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to create file graph: {e}")
            return False
    
    def _create_entity_node(self, session, entity: CodeEntity, file_node_id: str, pr_id: str):
        """Create a node for a code entity."""
        entity_id = f"entity:{file_node_id}:{entity.name}:{entity.start_line}"
        
        # Determine node labels based on entity type
        labels = ["CodeEntity"]
        if entity.type == "class":
            labels.append("Class")
        elif entity.type in ["function", "method"]:
            labels.append("Function")
        elif entity.type == "import":
            labels.append("Import")
        elif entity.type == "variable":
            labels.append("Variable")
        
        # Create the entity node
        session.run(
            f"""
            MERGE (e:{':'.join(labels)} {{id: $entity_id}})
            SET e.name = $name,
                e.type = $type,
                e.start_line = $start_line,
                e.end_line = $end_line,
                e.start_column = $start_column,
                e.end_column = $end_column,
                e.content_preview = $content_preview,
                e.parent = $parent,
                e.pr_id = $pr_id,
                e.updated_at = datetime()
            """,
            entity_id=entity_id,
            name=entity.name,
            type=entity.type,
            start_line=entity.start_line,
            end_line=entity.end_line,
            start_column=entity.start_column,
            end_column=entity.end_column,
            content_preview=entity.content[:200] if entity.content else "",
            parent=entity.parent,
            pr_id=pr_id
        )
        
        # Create relationship between entity and file
        session.run(
            """
            MATCH (f:File {id: $file_id})
            MATCH (e:CodeEntity {id: $entity_id})
            MERGE (f)-[:CONTAINS]->(e)
            """,
            file_id=file_node_id,
            entity_id=entity_id
        )
        
        # Create parent-child relationships
        if entity.parent:
            parent_entity_id = f"entity:{file_node_id}:{entity.parent}"
            session.run(
                """
                MATCH (parent:CodeEntity)
                WHERE parent.id STARTS WITH $parent_prefix AND parent.name = $parent_name
                MATCH (child:CodeEntity {id: $child_id})
                MERGE (parent)-[:CONTAINS]->(child)
                """,
                parent_prefix=f"entity:{file_node_id}:",
                parent_name=entity.parent,
                child_id=entity_id
            )
    
    def _create_entity_relationships(self, session, entities: List[CodeEntity], file_node_id: str):
        """Create relationships between entities based on code analysis."""
        # This is a simplified implementation
        # In a real system, you'd analyze the code to find actual dependencies
        
        for entity in entities:
            if entity.type in ["function", "method"]:
                entity_id = f"entity:{file_node_id}:{entity.name}:{entity.start_line}"
                
                # Look for function calls in the content
                for other_entity in entities:
                    if (other_entity.name in entity.content and 
                        other_entity != entity and 
                        other_entity.type in ["function", "method", "class"]):
                        
                        other_entity_id = f"entity:{file_node_id}:{other_entity.name}:{other_entity.start_line}"
                        
                        try:
                            session.run(
                                """
                                MATCH (caller:CodeEntity {id: $caller_id})
                                MATCH (callee:CodeEntity {id: $callee_id})
                                MERGE (caller)-[:CALLS {created_at: datetime()}]->(callee)
                                """,
                                caller_id=entity_id,
                                callee_id=other_entity_id
                            )
                        except Exception as e:
                            logger.debug(f"Could not create CALLS relationship: {e}")
            
            # Create import relationships
            elif entity.type == "import":
                entity_id = f"entity:{file_node_id}:{entity.name}:{entity.start_line}"
                
                # Look for usage of imported entities
                for other_entity in entities:
                    if (entity.name.split()[-1] in other_entity.content and  # Last part of import
                        other_entity != entity):
                        
                        other_entity_id = f"entity:{file_node_id}:{other_entity.name}:{other_entity.start_line}"
                        
                        try:
                            session.run(
                                """
                                MATCH (import_entity:CodeEntity {id: $import_id})
                                MATCH (using_entity:CodeEntity {id: $using_id})
                                MERGE (using_entity)-[:USES {created_at: datetime()}]->(import_entity)
                                """,
                                import_id=entity_id,
                                using_id=other_entity_id
                            )
                        except Exception as e:
                            logger.debug(f"Could not create USES relationship: {e}")
    
    def get_file_dependencies(self, file_path: str, pr_id: str) -> List[Dict[str, Any]]:
        """Get dependencies for a specific file."""
        if not self.driver:
            return []
        
        try:
            with self.driver.session() as session:
                result = session.run(
                    """
                    MATCH (f:File {path: $file_path, pr_id: $pr_id})-[:CONTAINS]->(e:CodeEntity)
                    OPTIONAL MATCH (e)-[r]->(target:CodeEntity)
                    WHERE r IS NOT NULL
                    RETURN e.name as source_entity, type(r) as relationship, 
                           target.name as target_entity, target.type as target_type
                    """,
                    file_path=file_path,
                    pr_id=pr_id
                )
                
                return [dict(record) for record in result]
                
        except Exception as e:
            logger.error(f"Failed to get file dependencies: {e}")
            return []
    
    def get_entity_context(self, entity_name: str, file_path: str, pr_id: str) -> Dict[str, Any]:
        """Get context information for a specific entity."""
        if not self.driver:
            return {}
        
        try:
            with self.driver.session() as session:
                # Get entity details
                entity_result = session.run(
                    """
                    MATCH (f:File {path: $file_path, pr_id: $pr_id})-[:CONTAINS]->(e:CodeEntity {name: $entity_name})
                    RETURN e
                    """,
                    file_path=file_path,
                    entity_name=entity_name,
                    pr_id=pr_id
                )
                
                entity_record = entity_result.single()
                if not entity_record:
                    return {}
                
                entity = dict(entity_record["e"])
                
                # Get relationships
                relationships_result = session.run(
                    """
                    MATCH (f:File {path: $file_path, pr_id: $pr_id})-[:CONTAINS]->(e:CodeEntity {name: $entity_name})
                    OPTIONAL MATCH (e)-[r]->(target:CodeEntity)
                    WHERE r IS NOT NULL
                    RETURN type(r) as relationship_type, target.name as target_name, target.type as target_type
                    """,
                    file_path=file_path,
                    entity_name=entity_name,
                    pr_id=pr_id
                )
                
                relationships = [dict(record) for record in relationships_result if record["relationship_type"]]
                
                return {
                    "entity": entity,
                    "relationships": relationships
                }
                
        except Exception as e:
            logger.error(f"Failed to get entity context: {e}")
            return {}
    
    def analyze_code_complexity(self, pr_id: str) -> Dict[str, Any]:
        """Analyze code complexity metrics for a PR."""
        if not self.driver:
            return {}
        
        try:
            with self.driver.session() as session:
                # Get overall metrics
                metrics_result = session.run(
                    """
                    MATCH (f:File {pr_id: $pr_id})
                    OPTIONAL MATCH (f)-[:CONTAINS]->(e:CodeEntity)
                    RETURN COUNT(DISTINCT f) as total_files,
                           COUNT(e) as total_entities,
                           COUNT(DISTINCT e.type) as entity_types,
                           AVG(f.total_lines) as avg_file_lines
                    """,
                    pr_id=pr_id
                )
                
                metrics = dict(metrics_result.single())
                
                # Get complexity by file
                complexity_result = session.run(
                    """
                    MATCH (f:File {pr_id: $pr_id})
                    OPTIONAL MATCH (f)-[:CONTAINS]->(e:CodeEntity)
                    WITH f, COUNT(e) as entity_count, 
                         SIZE([(e)-[:CALLS]->() WHERE e IS NOT NULL | 1]) as outgoing_calls,
                         SIZE([()<-[:CALLS]-(e) WHERE e IS NOT NULL | 1]) as incoming_calls
                    RETURN f.path as file_path,
                           COALESCE(f.total_lines, 0) as lines,
                           entity_count,
                           outgoing_calls,
                           incoming_calls,
                           (outgoing_calls + incoming_calls) as total_coupling
                    ORDER BY total_coupling DESC
                    """,
                    pr_id=pr_id
                )
                
                file_complexity = [dict(record) for record in complexity_result]
                
                return {
                    "overall_metrics": metrics,
                    "file_complexity": file_complexity
                }
                
        except Exception as e:
            logger.error(f"Failed to analyze code complexity: {e}")
            return {}
    
    def find_similar_patterns(self, entity_name: str, entity_type: str, pr_id: str) -> List[Dict[str, Any]]:
        """Find similar code patterns in the codebase."""
        if not self.driver:
            return []
        
        try:
            with self.driver.session() as session:
                result = session.run(
                    """
                    MATCH (e:CodeEntity {name: $entity_name, type: $entity_type, pr_id: $pr_id})
                    MATCH (similar:CodeEntity {type: $entity_type})
                    WHERE similar.pr_id = $pr_id AND similar.id <> e.id
                    AND similar.name CONTAINS $entity_name OR $entity_name CONTAINS similar.name
                    RETURN similar.name as name, similar.type as type, 
                           similar.start_line as line, similar.content_preview as preview
                    LIMIT 10
                    """,
                    entity_name=entity_name,
                    entity_type=entity_type,
                    pr_id=pr_id
                )
                
                return [dict(record) for record in result]
                
        except Exception as e:
            logger.error(f"Failed to find similar patterns: {e}")
            return []
    
    def cleanup_pr_data(self, pr_id: str):
        """Clean up knowledge graph data for a specific PR."""
        if not self.driver:
            return
        
        try:
            with self.driver.session() as session:
                session.run(
                    """
                    MATCH (n {pr_id: $pr_id})
                    DETACH DELETE n
                    """,
                    pr_id=pr_id
                )
                
                logger.info(f"Cleaned up knowledge graph data for PR: {pr_id}")
                
        except Exception as e:
            logger.error(f"Failed to cleanup PR data: {e}")
    
    def get_graph_statistics(self, pr_id: str) -> Dict[str, Any]:
        """Get comprehensive statistics about the knowledge graph for a PR."""
        if not self.driver:
            return {}
        
        try:
            with self.driver.session() as session:
                # Basic node counts
                node_stats = session.run(
                    """
                    MATCH (n {pr_id: $pr_id})
                    RETURN 
                        labels(n)[0] as node_type,
                        count(*) as count
                    """,
                    pr_id=pr_id
                )
                
                node_counts = {record["node_type"]: record["count"] for record in node_stats}
                
                # Relationship counts
                rel_stats = session.run(
                    """
                    MATCH (n {pr_id: $pr_id})-[r]->(m {pr_id: $pr_id})
                    RETURN 
                        type(r) as relationship_type,
                        count(*) as count
                    """,
                    pr_id=pr_id
                )
                
                relationship_counts = {record["relationship_type"]: record["count"] for record in rel_stats}
                
                # Entity type distribution
                entity_types = session.run(
                    """
                    MATCH (e:CodeEntity {pr_id: $pr_id})
                    RETURN 
                        e.type as entity_type,
                        count(*) as count
                    ORDER BY count DESC
                    """,
                    pr_id=pr_id
                )
                
                entity_distribution = {record["entity_type"]: record["count"] for record in entity_types}
                
                return {
                    "node_counts": node_counts,
                    "relationship_counts": relationship_counts,
                    "entity_distribution": entity_distribution,
                    "total_nodes": sum(node_counts.values()),
                    "total_relationships": sum(relationship_counts.values())
                }
                
        except Exception as e:
            logger.error(f"Failed to get graph statistics: {e}")
            return {}
