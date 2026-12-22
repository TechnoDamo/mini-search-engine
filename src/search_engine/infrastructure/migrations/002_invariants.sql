-- Enforce source/format and hierarchy rules even for adapter mistakes.
CREATE TRIGGER content_source_insert BEFORE INSERT ON content_documents BEGIN
 SELECT CASE WHEN (NEW.web_resource_id IS NULL AND (SELECT name FROM content_document_formats WHERE id=NEW.format_id)='HTML') OR (NEW.web_resource_id IS NOT NULL AND (SELECT name FROM content_document_formats WHERE id=NEW.format_id)<>'HTML') THEN RAISE(ABORT,'Document source and format disagree') END;
 SELECT CASE WHEN NEW.web_resource_id IS NOT NULL AND (SELECT t.name FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id WHERE w.id=NEW.web_resource_id)<>'page' THEN RAISE(ABORT,'Only pages own documents') END;
END;
CREATE TRIGGER content_source_update BEFORE UPDATE OF web_resource_id,format_id ON content_documents BEGIN
 SELECT CASE WHEN (NEW.web_resource_id IS NULL AND (SELECT name FROM content_document_formats WHERE id=NEW.format_id)='HTML') OR (NEW.web_resource_id IS NOT NULL AND (SELECT name FROM content_document_formats WHERE id=NEW.format_id)<>'HTML') THEN RAISE(ABORT,'Document source and format disagree') END;
 SELECT CASE WHEN NEW.web_resource_id IS NOT NULL AND (SELECT t.name FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id WHERE w.id=NEW.web_resource_id)<>'page' THEN RAISE(ABORT,'Only pages own documents') END;
END;
CREATE TRIGGER web_hierarchy_insert BEFORE INSERT ON web_resources BEGIN
 SELECT CASE WHEN ((SELECT name FROM web_resource_types WHERE id=NEW.type_id)='website')<>(NEW.parent_id IS NULL) THEN RAISE(ABORT,'Website must be the hierarchy root') END;
 SELECT CASE WHEN (SELECT t.name FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id WHERE w.id=NEW.parent_id)='page' THEN RAISE(ABORT,'Pages cannot have children') END;
END;
CREATE TRIGGER web_hierarchy_update BEFORE UPDATE OF parent_id,type_id ON web_resources BEGIN
 SELECT CASE WHEN ((SELECT name FROM web_resource_types WHERE id=NEW.type_id)='website')<>(NEW.parent_id IS NULL) THEN RAISE(ABORT,'Website must be the hierarchy root') END;
 SELECT CASE WHEN (SELECT t.name FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id WHERE w.id=NEW.parent_id)='page' THEN RAISE(ABORT,'Pages cannot have children') END;
 SELECT CASE WHEN NEW.id=NEW.parent_id OR EXISTS(WITH RECURSIVE ancestors(id,parent_id) AS (SELECT id,parent_id FROM web_resources WHERE id=NEW.parent_id UNION SELECT w.id,w.parent_id FROM web_resources w JOIN ancestors a ON a.parent_id=w.id) SELECT 1 FROM ancestors WHERE id=NEW.id) THEN RAISE(ABORT,'Hierarchy cycle') END;
 SELECT CASE WHEN (SELECT name FROM web_resource_types WHERE id=NEW.type_id)='page' AND EXISTS(SELECT 1 FROM web_resources WHERE parent_id=NEW.id) THEN RAISE(ABORT,'Pages cannot have children') END;
END;
CREATE TRIGGER alias_page_insert BEFORE INSERT ON web_url_aliases BEGIN
 SELECT CASE WHEN (SELECT t.name FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id WHERE w.id=NEW.resource_id)<>'page' THEN RAISE(ABORT,'Aliases reference pages only') END;
END;
CREATE TRIGGER alias_page_update BEFORE UPDATE ON web_url_aliases BEGIN
 SELECT CASE WHEN (SELECT t.name FROM web_resources w JOIN web_resource_types t ON t.id=w.type_id WHERE w.id=NEW.resource_id)<>'page' THEN RAISE(ABORT,'Aliases reference pages only') END;
END;
CREATE TRIGGER collection_type_update BEFORE UPDATE OF type_id ON collections BEGIN
 SELECT CASE WHEN (SELECT name FROM collection_types WHERE id=NEW.type_id)='web' AND EXISTS(SELECT 1 FROM collection_documents WHERE collection_id=NEW.id) THEN RAISE(ABORT,'Web collection has local members') END;
 SELECT CASE WHEN (SELECT name FROM collection_types WHERE id=NEW.type_id)='local' AND EXISTS(SELECT 1 FROM collection_web_resources WHERE collection_id=NEW.id) THEN RAISE(ABORT,'Local collection has web members') END;
END;
