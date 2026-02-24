CREATE TABLE `cmd` (
  `id` int PRIMARY KEY AUTO_INCREMENT,
  `parent_id` int COMMENT 'Parent folder ID; null for root',
  `name` varchar(255) COMMENT 'File or folder name',
  `type` varchar(255) COMMENT 'folder or file',
  `description` varchar(255) COMMENT 'Optional description of file/folder'
);

CREATE TABLE `files` (
  `id` int PRIMARY KEY AUTO_INCREMENT,
  `sim_cmd_id` int,
  `filename` varchar(255),
  `file_type` varchar(255),
  `description` varchar(255)
);

CREATE TABLE `packages` (
  `id` int PRIMARY KEY AUTO_INCREMENT,
  `name` varchar(255),
  `path` varchar(255) COMMENT 'Path inside pkg folder',
  `description` varchar(255)
);

CREATE TABLE `registry` (
  `id` int PRIMARY KEY AUTO_INCREMENT,
  `package_id` int,
  `install_date` datetime,
  `version` varchar(255),
  `description` varchar(255)
);

ALTER TABLE `cmd` ADD FOREIGN KEY (`parent_id`) REFERENCES `cmd` (`id`);

ALTER TABLE `files` ADD FOREIGN KEY (`sim_cmd_id`) REFERENCES `cmd` (`id`);

ALTER TABLE `registry` ADD FOREIGN KEY (`package_id`) REFERENCES `packages` (`id`);
