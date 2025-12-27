Feature: Mastodon Follow Manager
  As a Mastodon user
  I want to manage my follows automatically
  So that I can engage with people who interact with my content and clean up my following list

  Scenario: Engagement follow for users who liked my posts
    Given I have a Mastodon account with posts that have been liked
    And there are users who have liked my posts and follow less than 5000 accounts
    And I am not already following these users
    When I run the engagement follow command
    Then I should follow these users
    And store follow requests for accounts requiring approval

  Scenario: Engagement follow for users who boosted my posts
    Given I have a Mastodon account with posts that have been boosted
    And there are users who have boosted my posts and follow less than 5000 accounts
    And I am not already following these users
    When I run the engagement follow command
    Then I should follow these users
    And store follow requests for accounts requiring approval

  Scenario: Cleanup accounts that follow too many people
    Given I am following accounts that follow more than 5000 accounts
    When I run the cleanup command
    Then I should unfollow these accounts

  Scenario: Cleanup accounts that don't follow back with no interaction
    Given I am following accounts that don't follow me back
    And we have no interaction history
    When I run the cleanup command
    Then I should unfollow these accounts

  Scenario: Cleanup accounts that don't follow back with old interactions
    Given I am following accounts that don't follow me back
    And our last interaction was more than 3 months ago
    When I run the cleanup command
    Then I should unfollow these accounts